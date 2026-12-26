"""Nghiệp vụ quản lý template thẩm định (Admin): CRUD, nhân bản sâu, kích hoạt, xóa mềm/thật, sắp xếp, seed.

Commit do `get_session` hoặc `session_scope` đảm nhiệm; service chỉ flush để các thao tác nhiều bước
(kích hoạt tắt cũ + bật mới, tạo section + tạo field COMMENTARY, nhân bản sâu) nằm gọn trong một transaction.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError
from app.modules.appraisal.catalog import (
    COMMENTARY_FIELD_CODE,
    COMMENTARY_FIELD_NAME,
    DATA_TYPES,
    FORMULA_DATA_TYPES,
    FORMULA_KEYS,
    FORMULA_KEYS_BY_KEY,
    SOURCE_KEYS,
    SOURCE_KEYS_BY_KEY,
)
from app.modules.appraisal.defaults import (
    CLARIFICATION_SECTION_TITLE,
    CROSS_CHECK_SECTION_TITLE,
    DEFAULT_PAGES,
    DEFAULT_TEMPLATE_DESCRIPTION,
    DEFAULT_TEMPLATE_NAME,
    DETAIL_SUMMARY_SECTION_TITLES,
    LEGACY_RISK_SECTION_TITLE,
    OVERALL_ASSESSMENT_SECTION_TITLE,
    SCREENING_FIELD_CODE,
    FieldDefault,
)
from app.modules.appraisal.dtos.appraisal_admin import (
    AppraisalCatalogOut,
    DataTypeOut,
    FieldCreate,
    FieldUpdate,
    FormulaKeyOut,
    PageCreate,
    PageUpdate,
    SectionCreate,
    SectionUpdate,
    SourceKeyOut,
    TemplateCreate,
    TemplateUpdate,
)
from app.modules.appraisal.enums import AppraisalDataType, AppraisalLayout, AppraisalSourceType
from app.modules.appraisal.models import AppraisalField, AppraisalPage, AppraisalSection, AppraisalTemplate
from app.modules.appraisal.repositories import (
    AppraisalFieldRepository,
    AppraisalPageRepository,
    AppraisalSectionRepository,
    AppraisalTemplateRepository,
)


@dataclass
class SectionTree:
    section: AppraisalSection
    fields: list[AppraisalField]


@dataclass
class PageTree:
    page: AppraisalPage
    sections: list[SectionTree]


@dataclass
class TemplateTree:
    template: AppraisalTemplate
    pages: list[PageTree]

    @property
    def page_count(self) -> int:
        return len(self.pages)

    @property
    def section_count(self) -> int:
        return sum(len(p.sections) for p in self.pages)


def get_catalog() -> AppraisalCatalogOut:
    """Trả danh mục source_key, formula_key, data_type cố định cho dropdown Admin."""
    return AppraisalCatalogOut(
        source_keys=[
            SourceKeyOut(
                key=s.key,
                group=s.group,
                label=s.label,
                layout=s.layout.value,
                data_type=s.data_type.value,
                list_root=s.list_root,
            )
            for s in SOURCE_KEYS
        ],
        formula_keys=[
            FormulaKeyOut(
                key=f.key,
                label=f.label,
                expression=f.expression,
                source_field_codes=list(f.source_field_codes),
                data_type=f.data_type.value,
                requires_previous_period=f.requires_previous_period,
            )
            for f in FORMULA_KEYS
        ],
        data_types=[DataTypeOut(key=d.key.value, label=d.label) for d in DATA_TYPES],
    )


def _normalize_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _normalize_choice_options(options: list[str] | None) -> list[str]:
    if not options:
        raise BadRequestError("Field kiểu lựa chọn (CHOICE) phải có ít nhất một giá trị trong options")
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in options:
        item = raw.strip()
        if not item:
            raise BadRequestError("Giá trị trong options không được để trống")
        if item in seen:
            raise BadRequestError(f"Giá trị lựa chọn bị trùng: '{item}'")
        seen.add(item)
        cleaned.append(item)
    return cleaned


class AppraisalTemplateService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.templates = AppraisalTemplateRepository(session)
        self.pages = AppraisalPageRepository(session)
        self.sections = AppraisalSectionRepository(session)
        self.fields = AppraisalFieldRepository(session)

    async def _refresh(self, obj):
        """Nạp lại updated_at do trigger DB cập nhật sau flush."""
        await self.session.refresh(obj)
        return obj

    # ── Template ─────────────────────────────────────────────────────────────

    async def list_templates(self) -> list[tuple[AppraisalTemplate, int, int]]:
        return await self.templates.list_with_counts()

    async def get_detail(self, template_id: uuid.UUID) -> TemplateTree:
        tpl = await self.templates.get_live_or_raise(template_id)
        return await self._load_tree(tpl)

    async def _load_tree(self, tpl: AppraisalTemplate) -> TemplateTree:
        pages = await self.pages.list_by_template(tpl.template_id)
        sections = await self.sections.list_by_pages([p.page_id for p in pages])
        fields = await self.fields.list_by_sections([s.section_id for s in sections])

        fields_by_section: dict[uuid.UUID, list[AppraisalField]] = defaultdict(list)
        for f in fields:
            fields_by_section[f.section_id].append(f)

        sections_by_page: dict[uuid.UUID, list[SectionTree]] = defaultdict(list)
        for s in sections:
            sections_by_page[s.page_id].append(SectionTree(section=s, fields=fields_by_section[s.section_id]))

        return TemplateTree(
            template=tpl,
            pages=[PageTree(page=p, sections=sections_by_page[p.page_id]) for p in pages],
        )

    async def create_template(
        self, body: TemplateCreate, *, created_by: uuid.UUID | None = None
    ) -> TemplateTree:
        if body.clone_from is not None:
            return await self._clone_template(body, created_by=created_by)
        tpl = await self.templates.create(
            name=body.name,
            description=_normalize_optional_text(body.description),
            is_active=False,
            created_by=created_by,
        )
        return TemplateTree(template=tpl, pages=[])

    async def _clone_template(
        self, body: TemplateCreate, *, created_by: uuid.UUID | None = None
    ) -> TemplateTree:
        assert body.clone_from is not None
        source = await self.get_detail(body.clone_from)
        desc = (
            _normalize_optional_text(body.description)
            if "description" in body.model_fields_set
            else source.template.description
        )
        new_tpl = await self.templates.create(
            name=body.name,
            description=desc,
            is_active=False,
            created_by=created_by,
        )
        cloned_pages: list[PageTree] = []
        for page_tree in source.pages:
            src_page = page_tree.page
            new_page = await self.pages.create(
                template_id=new_tpl.template_id,
                title=src_page.title,
                position=src_page.position,
                show_condition=src_page.show_condition,
            )
            cloned_sections: list[SectionTree] = []
            for sec_tree in page_tree.sections:
                src_sec = sec_tree.section
                new_sec = await self.sections.create(
                    page_id=new_page.page_id,
                    title=src_sec.title,
                    layout=src_sec.layout,
                    instruction=src_sec.instruction,
                    position=src_sec.position,
                )
                cloned_fields: list[AppraisalField] = []
                has_commentary = False
                for src_field in sec_tree.fields:
                    if src_field.source_type == AppraisalSourceType.COMMENTARY.value:
                        has_commentary = True
                    new_field = await self.fields.create(
                        section_id=new_sec.section_id,
                        code=src_field.code,
                        name=src_field.name,
                        source_type=src_field.source_type,
                        data_type=src_field.data_type,
                        options=list(src_field.options) if src_field.options is not None else None,
                        hint=src_field.hint,
                        source_key=src_field.source_key,
                        formula_key=src_field.formula_key,
                        position=src_field.position,
                    )
                    cloned_fields.append(new_field)
                if not has_commentary:
                    cloned_fields.append(await self._create_commentary_field(new_sec.section_id))
                cloned_sections.append(SectionTree(section=new_sec, fields=cloned_fields))
            cloned_pages.append(PageTree(page=new_page, sections=cloned_sections))
        return TemplateTree(template=new_tpl, pages=cloned_pages)

    async def update_template(self, template_id: uuid.UUID, body: TemplateUpdate) -> AppraisalTemplate:
        tpl = await self.templates.get_live_or_raise(template_id)
        values = body.model_dump(exclude_unset=True)
        if values.get("name") is None:
            values.pop("name", None)
        if "description" in values:
            values["description"] = _normalize_optional_text(values["description"])
        return await self._refresh(await self.templates.update(tpl, **values)) if values else tpl

    async def delete_template(self, template_id: uuid.UUID) -> None:
        tpl = await self.templates.get_live_or_raise(template_id)
        if tpl.is_active:
            raise ConflictError("Không thể xóa template đang kích hoạt; hãy kích hoạt template khác trước")
        if await self.templates.is_used(template_id):
            await self.templates.soft_delete(tpl)
        else:
            await self.templates.delete(tpl)

    async def activate_template(self, template_id: uuid.UUID) -> AppraisalTemplate:
        tpl = await self.templates.get_live_or_raise(template_id)
        if tpl.is_active:
            return tpl
        _, section_count = await self.templates.count_pages_and_sections(template_id)
        if section_count == 0:
            raise BadRequestError("Template chưa có section nào nên không thể kích hoạt")
        # Tắt template cũ trước (unique partial index chỉ cho 1 dòng active), trong cùng transaction.
        await self.templates.deactivate_all()
        return await self._refresh(await self.templates.update(tpl, is_active=True))

    # ── Page ─────────────────────────────────────────────────────────────────

    async def add_page(self, template_id: uuid.UUID, body: PageCreate) -> AppraisalPage:
        await self.templates.get_live_or_raise(template_id)
        position = await self.pages.next_position(template_id)
        return await self.pages.create(
            template_id=template_id,
            title=body.title,
            position=position,
            show_condition=body.show_condition.value if body.show_condition is not None else None,
        )

    async def update_page(self, page_id: uuid.UUID, body: PageUpdate) -> AppraisalPage:
        page = await self.pages.get_live_or_raise(page_id)
        values = body.model_dump(exclude_unset=True)
        if values.get("title") is None:
            values.pop("title", None)
        if "show_condition" in values and values["show_condition"] is not None:
            values["show_condition"] = values["show_condition"].value
        return await self._refresh(await self.pages.update(page, **values)) if values else page

    async def delete_page(self, page_id: uuid.UUID) -> None:
        page = await self.pages.get_live_or_raise(page_id)
        if await self.pages.is_used(page_id):
            await self.pages.soft_delete(page)
        else:
            await self.pages.delete(page)

    async def reorder_pages(self, template_id: uuid.UUID, page_ids: list[uuid.UUID]) -> list[AppraisalPage]:
        await self.templates.get_live_or_raise(template_id)
        current = await self.pages.list_by_template(template_id)
        by_id = {p.page_id: p for p in current}
        if len(set(page_ids)) != len(page_ids):
            raise BadRequestError("Danh sách page_id bị trùng")
        if set(page_ids) != set(by_id):
            raise BadRequestError("Danh sách page_id phải gồm đúng tất cả trang của template")
        for pos, pid in enumerate(page_ids):
            if by_id[pid].position != pos:
                by_id[pid].position = pos
        await self.session.flush()
        return [await self._refresh(by_id[pid]) for pid in page_ids]

    # ── Section ──────────────────────────────────────────────────────────────

    async def _create_commentary_field(self, section_id: uuid.UUID) -> AppraisalField:
        return await self.fields.create(
            section_id=section_id,
            code=COMMENTARY_FIELD_CODE,
            name=COMMENTARY_FIELD_NAME,
            source_type=AppraisalSourceType.COMMENTARY.value,
            data_type=AppraisalDataType.TEXT.value,
            position=0,
        )

    async def add_section(self, page_id: uuid.UUID, body: SectionCreate) -> SectionTree:
        await self.pages.get_live_or_raise(page_id)
        position = await self.sections.next_position(page_id)
        section = await self.sections.create(
            page_id=page_id,
            title=body.title,
            layout=body.layout.value,
            instruction=_normalize_optional_text(body.instruction),
            position=position,
        )
        commentary = await self._create_commentary_field(section.section_id)
        return SectionTree(section=section, fields=[commentary])

    async def update_section(self, section_id: uuid.UUID, body: SectionUpdate) -> AppraisalSection:
        section = await self.sections.get_live_or_raise(section_id)
        values = body.model_dump(exclude_unset=True)
        for required in ("title", "layout"):
            if required in values and values[required] is None:
                values.pop(required)
        if "instruction" in values:
            values["instruction"] = _normalize_optional_text(values["instruction"])
        if "layout" in values:
            new_layout = values["layout"].value
            if new_layout != section.layout:
                await self._validate_section_layout_change(section_id, new_layout)
            values["layout"] = new_layout
        return await self._refresh(await self.sections.update(section, **values)) if values else section

    async def _validate_section_layout_change(self, section_id: uuid.UUID, new_layout: str) -> None:
        existing_fields = await self.fields.list_by_section(section_id)
        system_fields = [f for f in existing_fields if f.source_type == AppraisalSourceType.SYSTEM.value]
        for f in system_fields:
            spec = SOURCE_KEYS_BY_KEY.get(f.source_key or "")
            if spec is None or spec.layout.value != new_layout:
                raise BadRequestError(
                    f"Không thể đổi layout sang {new_layout} vì field '{f.code}' dùng source_key '{f.source_key}' "
                    "không tương thích"
                )

    async def delete_section(self, section_id: uuid.UUID) -> None:
        section = await self.sections.get_live_or_raise(section_id)
        if await self.sections.is_used(section_id):
            await self.sections.soft_delete(section)
        else:
            await self.sections.delete(section)

    async def reorder_sections(self, page_id: uuid.UUID, section_ids: list[uuid.UUID]) -> list[AppraisalSection]:
        await self.pages.get_live_or_raise(page_id)
        current = await self.sections.list_by_page(page_id)
        by_id = {s.section_id: s for s in current}
        if len(set(section_ids)) != len(section_ids):
            raise BadRequestError("Danh sách section_id bị trùng")
        if set(section_ids) != set(by_id):
            raise BadRequestError("Danh sách section_id phải gồm đúng tất cả section của trang")
        for pos, sid in enumerate(section_ids):
            if by_id[sid].position != pos:
                by_id[sid].position = pos
        await self.session.flush()
        return [await self._refresh(by_id[sid]) for sid in section_ids]

    # ── Field ────────────────────────────────────────────────────────────────

    async def _validate_field_spec(
        self,
        section: AppraisalSection,
        *,
        code: str,
        source_type: AppraisalSourceType,
        data_type: AppraisalDataType,
        options: list[str] | None,
        source_key: str | None,
        formula_key: str | None,
        exclude_field_id: uuid.UUID | None = None,
    ) -> list[str] | None:
        if source_type == AppraisalSourceType.COMMENTARY:
            raise BadRequestError("Không thể thêm hoặc sửa field loại COMMENTARY")

        if await self.fields.exists_live_code(section.section_id, code, exclude_field_id=exclude_field_id):
            raise ConflictError(f"Mã field '{code}' đã tồn tại trong section")

        # Kiểm tra source_key / formula_key theo source_type
        if source_type == AppraisalSourceType.SYSTEM:
            if not source_key:
                raise BadRequestError("Field loại SYSTEM bắt buộc phải có source_key")
            if formula_key is not None:
                raise BadRequestError("Field loại SYSTEM không được có formula_key")
            spec = SOURCE_KEYS_BY_KEY.get(source_key)
            if spec is None:
                raise BadRequestError(f"source_key '{source_key}' không thuộc danh mục hợp lệ")
            if spec.layout.value != section.layout:
                raise BadRequestError(
                    f"source_key '{source_key}' (layout {spec.layout.value}) không tương thích với section layout "
                    f"{section.layout}"
                )
            if section.layout == AppraisalLayout.LIST.value:
                existing = await self.fields.list_by_section(section.section_id)
                for other in existing:
                    if other.field_id == exclude_field_id:
                        continue
                    if other.source_type != AppraisalSourceType.SYSTEM.value or not other.source_key:
                        continue
                    other_spec = SOURCE_KEYS_BY_KEY.get(other.source_key)
                    if other_spec is not None and other_spec.list_root != spec.list_root:
                        raise BadRequestError(
                            f"Mọi field SYSTEM trong section LIST phải cùng danh sách gốc "
                            f"(đang có '{other_spec.list_root}', không thể thêm '{spec.list_root}')"
                        )
        elif source_type == AppraisalSourceType.FORMULA:
            if not formula_key:
                raise BadRequestError("Field loại FORMULA bắt buộc phải có formula_key")
            if source_key is not None:
                raise BadRequestError("Field loại FORMULA không được có source_key")
            if formula_key not in FORMULA_KEYS_BY_KEY:
                raise BadRequestError(f"formula_key '{formula_key}' không thuộc danh mục hợp lệ")
            if data_type not in FORMULA_DATA_TYPES:
                raise BadRequestError("Field loại FORMULA chỉ hỗ trợ kiểu dữ liệu PERCENT hoặc NUMBER")
        else:  # EXTRACT
            if source_key is not None:
                raise BadRequestError("Field loại EXTRACT không được có source_key")
            if formula_key is not None:
                raise BadRequestError("Field loại EXTRACT không được có formula_key")

        # Kiểm tra options theo data_type
        if data_type == AppraisalDataType.CHOICE:
            return _normalize_choice_options(options)
        if options is not None:
            raise BadRequestError("Chỉ field kiểu lựa chọn (CHOICE) mới được có options")
        return None

    async def add_field(self, section_id: uuid.UUID, body: FieldCreate) -> AppraisalField:
        section = await self.sections.get_live_or_raise(section_id)
        source_key = _normalize_optional_text(body.source_key)
        formula_key = _normalize_optional_text(body.formula_key)
        options = await self._validate_field_spec(
            section,
            code=body.code,
            source_type=body.source_type,
            data_type=body.data_type,
            options=body.options,
            source_key=source_key,
            formula_key=formula_key,
        )
        position = await self.fields.next_position(section_id)
        return await self.fields.create(
            section_id=section_id,
            code=body.code,
            name=body.name,
            source_type=body.source_type.value,
            data_type=body.data_type.value,
            options=options,
            hint=_normalize_optional_text(body.hint),
            source_key=source_key,
            formula_key=formula_key,
            position=position,
        )

    async def update_field(self, field_id: uuid.UUID, body: FieldUpdate) -> AppraisalField:
        field = await self.fields.get_live_or_raise(field_id)
        if field.source_type == AppraisalSourceType.COMMENTARY.value:
            raise BadRequestError("Field COMMENTARY do hệ thống quản lý, không thể sửa")
        section = await self.sections.get_live_or_raise(field.section_id)

        raw = body.model_dump(exclude_unset=True)
        for required in ("code", "name", "source_type", "data_type"):
            if required in raw and raw[required] is None:
                raw.pop(required)
        if not raw:
            return field

        new_code = raw.get("code", field.code)
        new_name = raw.get("name", field.name)
        new_source_type = raw.get("source_type", AppraisalSourceType(field.source_type))
        new_data_type = raw.get("data_type", AppraisalDataType(field.data_type))
        new_hint = _normalize_optional_text(raw["hint"]) if "hint" in raw else field.hint

        # Khi đổi source_type / data_type sang loại không dùng key/options cũ và client không gửi tường minh thì xóa gọn.
        if "source_key" in raw:
            new_source_key = _normalize_optional_text(raw["source_key"])
        elif new_source_type != AppraisalSourceType.SYSTEM:
            new_source_key = None
        else:
            new_source_key = field.source_key

        if "formula_key" in raw:
            new_formula_key = _normalize_optional_text(raw["formula_key"])
        elif new_source_type != AppraisalSourceType.FORMULA:
            new_formula_key = None
        else:
            new_formula_key = field.formula_key

        if "options" in raw:
            new_options = raw["options"]
        elif new_data_type != AppraisalDataType.CHOICE:
            new_options = None
        else:
            new_options = field.options

        validated_options = await self._validate_field_spec(
            section,
            code=new_code,
            source_type=new_source_type,
            data_type=new_data_type,
            options=new_options,
            source_key=new_source_key,
            formula_key=new_formula_key,
            exclude_field_id=field.field_id,
        )
        updated = await self.fields.update(
            field,
            code=new_code,
            name=new_name,
            source_type=new_source_type.value,
            data_type=new_data_type.value,
            options=validated_options,
            hint=new_hint,
            source_key=new_source_key,
            formula_key=new_formula_key,
        )
        return await self._refresh(updated)

    async def delete_field(self, field_id: uuid.UUID) -> None:
        field = await self.fields.get_live_or_raise(field_id)
        if field.source_type == AppraisalSourceType.COMMENTARY.value:
            raise BadRequestError("Không thể xóa field COMMENTARY của section")
        if await self.fields.is_used(field_id):
            await self.fields.soft_delete(field)
        else:
            await self.fields.delete(field)

    async def reorder_fields(self, section_id: uuid.UUID, field_ids: list[uuid.UUID]) -> list[AppraisalField]:
        await self.sections.get_live_or_raise(section_id)
        current = await self.fields.list_by_section(section_id)
        by_id = {f.field_id: f for f in current}
        regular_ids = {f.field_id for f in current if f.source_type != AppraisalSourceType.COMMENTARY.value}
        commentary_fields = [f for f in current if f.source_type == AppraisalSourceType.COMMENTARY.value]

        if len(set(field_ids)) != len(field_ids):
            raise BadRequestError("Danh sách field_id bị trùng")

        given = set(field_ids)
        if given == regular_ids:
            for pos, fid in enumerate(field_ids):
                by_id[fid].position = pos
            for cf in commentary_fields:
                cf.position = len(field_ids)
            ordered_ids = [*field_ids, *(cf.field_id for cf in commentary_fields)]
        elif given == set(by_id):
            for pos, fid in enumerate(field_ids):
                by_id[fid].position = pos
            ordered_ids = list(field_ids)
        else:
            raise BadRequestError("Danh sách field_id phải gồm đúng tất cả field của section")

        await self.session.flush()
        return [await self._refresh(by_id[fid]) for fid in ordered_ids]

    # ── Seed mặc định ────────────────────────────────────────────────────────

    def _field_create(self, field_def: FieldDefault) -> FieldCreate:
        return FieldCreate(
            code=field_def.code,
            name=field_def.name,
            source_type=field_def.source_type,
            data_type=field_def.data_type,
            options=list(field_def.options) if field_def.options is not None else None,
            hint=field_def.hint,
            source_key=field_def.source_key,
            formula_key=field_def.formula_key,
        )

    async def apply_screening_defaults(self) -> list[str]:
        """Bổ sung cổng sàng lọc của template mặc định vào template đang kích hoạt. Idempotent.

        Với mỗi section mặc định có field sàng lọc: thêm field đó nếu section cùng tên đã có trong trang cùng
        tên; chưa có section thì tạo section (đủ field) ngay sau section đứng trước nó trong template mặc định.
        Trả danh sách thay đổi đã làm (rỗng = không có gì để làm).
        """
        active = await self.templates.get_active()
        if active is None:
            raise BadRequestError("Chưa có template kích hoạt")
        tree = await self._load_tree(active)
        changes: list[str] = []
        for page_def in DEFAULT_PAGES:
            page_tree = next((p for p in tree.pages if p.page.title == page_def.title), None)
            if page_tree is None:
                continue
            by_title = {st.section.title: st for st in page_tree.sections}
            previous_title: str | None = None
            for sec_def in page_def.sections:
                screening = next((f for f in sec_def.fields if f.code == SCREENING_FIELD_CODE), None)
                existing = by_title.get(sec_def.title)
                if screening is not None and existing is not None:
                    if not any(f.code == SCREENING_FIELD_CODE and f.deleted_at is None for f in existing.fields):
                        await self.add_field(existing.section.section_id, self._field_create(screening))
                        changes.append(f"Thêm «{screening.name}» vào «{sec_def.title}»")
                elif screening is not None:
                    created = await self.add_section(
                        page_tree.page.page_id,
                        SectionCreate(title=sec_def.title, layout=sec_def.layout, instruction=sec_def.instruction),
                    )
                    for field_def in sec_def.fields:
                        await self.add_field(created.section.section_id, self._field_create(field_def))
                    order = [st.section.section_id for st in page_tree.sections]
                    anchor = by_title.get(previous_title) if previous_title else None
                    insert_at = order.index(anchor.section.section_id) + 1 if anchor is not None else len(order)
                    order.insert(insert_at, created.section.section_id)
                    await self.reorder_sections(page_tree.page.page_id, order)
                    page_tree = next(p for p in (await self._load_tree(active)).pages if p.page.page_id == page_tree.page.page_id)
                    by_title = {st.section.title: st for st in page_tree.sections}
                    changes.append(f"Tạo section «{sec_def.title}» trong trang «{page_def.title}»")
                previous_title = sec_def.title
        return changes

    async def apply_cross_check_defaults(self) -> list[str]:
        """Bổ sung field `vay_dai_han` và section «Đối chiếu chéo» vào template đang kích hoạt. Idempotent."""
        active = await self.templates.get_active()
        if active is None:
            raise BadRequestError("Chưa có template kích hoạt")
        tree = await self._load_tree(active)
        changes: list[str] = []

        for page_def in DEFAULT_PAGES:
            page_tree = next((p for p in tree.pages if p.page.title == page_def.title), None)
            if page_tree is None:
                continue
            by_title = {st.section.title: st for st in page_tree.sections}

            # 1. Bổ sung `vay_dai_han` vào các section Cân đối kế toán nếu chưa có
            for sec_def in page_def.sections:
                lt_field = next((f for f in sec_def.fields if f.code == "vay_dai_han"), None)
                existing = by_title.get(sec_def.title)
                if lt_field is not None and existing is not None:
                    if not any(f.code == "vay_dai_han" and f.deleted_at is None for f in existing.fields):
                        await self.add_field(existing.section.section_id, self._field_create(lt_field))
                        changes.append(f"Thêm «{lt_field.name}» vào «{sec_def.title}»")

            # 2. Bổ sung section «Đối chiếu chéo» vào đầu trang «Điều kiện và rủi ro» (hoặc thêm field còn thiếu)
            cc_def = next((s for s in page_def.sections if s.title == CROSS_CHECK_SECTION_TITLE), None)
            if cc_def is None:
                continue
            existing_cc = by_title.get(CROSS_CHECK_SECTION_TITLE)
            if existing_cc is not None:
                live_codes = {f.code for f in existing_cc.fields if f.deleted_at is None}
                for field_def in cc_def.fields:
                    if field_def.code not in live_codes:
                        await self.add_field(existing_cc.section.section_id, self._field_create(field_def))
                        changes.append(f"Thêm «{field_def.name}» vào «{CROSS_CHECK_SECTION_TITLE}»")
            else:
                created = await self.add_section(
                    page_tree.page.page_id,
                    SectionCreate(title=cc_def.title, layout=cc_def.layout, instruction=cc_def.instruction),
                )
                for field_def in cc_def.fields:
                    await self.add_field(created.section.section_id, self._field_create(field_def))
                order = [created.section.section_id, *[st.section.section_id for st in page_tree.sections]]
                await self.reorder_sections(page_tree.page.page_id, order)
                changes.append(f"Tạo section «{cc_def.title}» ở đầu trang «{page_def.title}»")

        return changes

    async def apply_judgement_defaults(self) -> list[str]:
        """Nâng cấp trang «Điều kiện và rủi ro» sang «Điểm cần làm rõ» (2 cột) và thêm «Đánh giá tổng hợp». Idempotent."""
        active = await self.templates.get_active()
        if active is None:
            raise BadRequestError("Chưa có template kích hoạt")
        tree = await self._load_tree(active)
        changes: list[str] = []

        risk_page_def = next((p for p in DEFAULT_PAGES if p.title == "Điều kiện và rủi ro"), None)
        if risk_page_def is None:
            return changes
        page_tree = next((p for p in tree.pages if p.page.title == risk_page_def.title), None)
        if page_tree is None:
            return changes

        by_title = {st.section.title: st for st in page_tree.sections}

        # 1. Nâng cấp section "Rủi ro và biện pháp giảm thiểu" -> "Điểm cần làm rõ" (2 cột)
        clar_def = next((s for s in risk_page_def.sections if s.title == CLARIFICATION_SECTION_TITLE), None)
        if clar_def is not None:
            existing_clar = by_title.get(CLARIFICATION_SECTION_TITLE) or by_title.get(LEGACY_RISK_SECTION_TITLE)
            if existing_clar is not None:
                sec = existing_clar.section
                if sec.title != clar_def.title or (sec.instruction or "").strip() != (clar_def.instruction or "").strip():
                    await self.update_section(
                        sec.section_id,
                        SectionUpdate(title=clar_def.title, instruction=clar_def.instruction),
                    )
                    changes.append(f"Cập nhật section «{sec.title}» thành «{clar_def.title}»")

                live_fields = {f.code: f for f in existing_clar.fields if f.deleted_at is None}
                # Đổi tên 2 cột giữ lại hoặc bổ sung nếu thiếu
                for f_def in clar_def.fields:
                    existing_f = live_fields.get(f_def.code)
                    if existing_f is None:
                        await self.add_field(sec.section_id, self._field_create(f_def))
                        changes.append(f"Thêm «{f_def.name}» vào «{clar_def.title}»")
                    elif existing_f.name != f_def.name:
                        await self.update_field(existing_f.field_id, FieldUpdate(name=f_def.name))
                        changes.append(f"Đổi tên cột «{existing_f.name}» thành «{f_def.name}»")

                # Xóa mềm 2 cột cũ (nhom_rui_ro, muc_do)
                for drop_code in ("nhom_rui_ro", "muc_do"):
                    drop_f = live_fields.get(drop_code)
                    if drop_f is not None:
                        await self.delete_field(drop_f.field_id)
                        changes.append(f"Gỡ cột «{drop_f.name}» khỏi «{clar_def.title}»")
            else:
                created = await self.add_section(
                    page_tree.page.page_id,
                    SectionCreate(title=clar_def.title, layout=clar_def.layout, instruction=clar_def.instruction),
                )
                for f_def in clar_def.fields:
                    await self.add_field(created.section.section_id, self._field_create(f_def))
                changes.append(f"Tạo section «{clar_def.title}» trong trang «{risk_page_def.title}»")

        # 2. Thêm hoặc cập nhật section "Đánh giá tổng hợp" và đưa lên đầu trang "Điều kiện và rủi ro"
        assess_def = next((s for s in risk_page_def.sections if s.title == OVERALL_ASSESSMENT_SECTION_TITLE), None)
        if assess_def is not None:
            existing_assess = by_title.get(OVERALL_ASSESSMENT_SECTION_TITLE)
            if existing_assess is None:
                created_assess = await self.add_section(
                    page_tree.page.page_id,
                    SectionCreate(
                        title=assess_def.title,
                        layout=assess_def.layout,
                        instruction=assess_def.instruction,
                    ),
                )
                order = [created_assess.section.section_id, *[st.section.section_id for st in page_tree.sections]]
                await self.reorder_sections(page_tree.page.page_id, order)
                changes.append(f"Tạo section «{assess_def.title}» ở đầu trang «{risk_page_def.title}»")
            else:
                if (existing_assess.section.instruction or "").strip() != (assess_def.instruction or "").strip():
                    await self.update_section(
                        existing_assess.section.section_id,
                        SectionUpdate(instruction=assess_def.instruction),
                    )
                    changes.append(f"Cập nhật chỉ dẫn section «{assess_def.title}»")
                if page_tree.sections and page_tree.sections[0].section.section_id != existing_assess.section.section_id:
                    order = [
                        existing_assess.section.section_id,
                        *[
                            st.section.section_id
                            for st in page_tree.sections
                            if st.section.section_id != existing_assess.section.section_id
                        ],
                    ]
                    await self.reorder_sections(page_tree.page.page_id, order)
                    changes.append(f"Đưa section «{assess_def.title}» lên đầu trang «{risk_page_def.title}»")

        # 3. Thêm section "Nhận định ..." vào đầu mỗi trang Giai đoạn 3 (Kinh doanh, Tài chính, Phương án vay, TSBĐ)
        for page_def in DEFAULT_PAGES:
            summary_def = next((s for s in page_def.sections if s.title in DETAIL_SUMMARY_SECTION_TITLES), None)
            if summary_def is None:
                continue
            detail_page_tree = next((p for p in tree.pages if p.page.title == page_def.title), None)
            if detail_page_tree is None:
                continue
            detail_by_title = {st.section.title: st for st in detail_page_tree.sections}
            existing_sum = detail_by_title.get(summary_def.title)
            if existing_sum is None:
                created = await self.add_section(
                    detail_page_tree.page.page_id,
                    SectionCreate(
                        title=summary_def.title,
                        layout=summary_def.layout,
                        instruction=summary_def.instruction,
                    ),
                )
                for f_def in summary_def.fields:
                    await self.add_field(created.section.section_id, self._field_create(f_def))
                order = [created.section.section_id, *[st.section.section_id for st in detail_page_tree.sections]]
                await self.reorder_sections(detail_page_tree.page.page_id, order)
                changes.append(f"Tạo section «{summary_def.title}» ở đầu trang «{page_def.title}»")
            else:
                if (existing_sum.section.instruction or "").strip() != (summary_def.instruction or "").strip():
                    await self.update_section(
                        existing_sum.section.section_id,
                        SectionUpdate(instruction=summary_def.instruction),
                    )
                    changes.append(f"Cập nhật chỉ dẫn section «{summary_def.title}»")
                live_codes = {f.code for f in existing_sum.fields if f.deleted_at is None}
                for f_def in summary_def.fields:
                    if f_def.code not in live_codes:
                        await self.add_field(existing_sum.section.section_id, self._field_create(f_def))
                        changes.append(f"Thêm «{f_def.name}» vào «{summary_def.title}»")

        return changes

    async def seed_default_template(
        self, *, created_by: uuid.UUID | None = None
    ) -> tuple[AppraisalTemplate, bool]:
        """Tạo và kích hoạt template mặc định (Phụ lục A) nếu chưa có template kích hoạt.

        Idempotent: nếu đã có template kích hoạt thì không làm gì; nếu đã có template mang tên mặc định
        thì kích hoạt lại mà không tạo trùng. Trả `(template, created)`.
        """
        active = await self.templates.get_active()
        if active is not None:
            return active, False

        existing = await self.templates.get_live_by_name(DEFAULT_TEMPLATE_NAME)
        if existing is not None:
            return await self.activate_template(existing.template_id), False

        tree = await self.create_template(
            TemplateCreate(name=DEFAULT_TEMPLATE_NAME, description=DEFAULT_TEMPLATE_DESCRIPTION),
            created_by=created_by,
        )
        tpl = tree.template
        for page_def in DEFAULT_PAGES:
            page = await self.add_page(
                tpl.template_id,
                PageCreate(title=page_def.title, show_condition=page_def.show_condition),
            )
            for sec_def in page_def.sections:
                sec_tree = await self.add_section(
                    page.page_id,
                    SectionCreate(title=sec_def.title, layout=sec_def.layout, instruction=sec_def.instruction),
                )
                for field_def in sec_def.fields:
                    await self.add_field(
                        sec_tree.section.section_id,
                        FieldCreate(
                            code=field_def.code,
                            name=field_def.name,
                            source_type=field_def.source_type,
                            data_type=field_def.data_type,
                            options=list(field_def.options) if field_def.options is not None else None,
                            hint=field_def.hint,
                            source_key=field_def.source_key,
                            formula_key=field_def.formula_key,
                        ),
                    )

        activated = await self.activate_template(tpl.template_id)
        return activated, True

