"""Chan doan: baseline co them doc_id + danh muc tai lieu o buoc viet query. Ghi ket qua vao scratchpad."""
import asyncio,json,sys,time,statistics as st
from datetime import datetime,UTC
from pathlib import Path
sys.path.insert(0,'C:/Users/ngant/DATN_N6')
from evals import baseline_rag as B, judge as J
from evals.config import get_eval_settings
from evals.schemas import TraceRecord
from evals.validate import load_golden_dataset
SP=Path(__file__).parent; s=get_eval_settings(); ds=load_golden_dataset(s.golden_path); g={q.id:q for q in ds.questions}
RULE="- Mỗi query có thể kèm `doc_id` để chỉ tìm trong một tài liệu. Câu hỏi nêu rõ tài liệu thì nên lọc theo đúng tài liệu đó. `doc_id` phải chép nguyên từ danh mục bên dưới.\n"
class V2(B.OneRoundRag):
    async def _catalog(self):
        d=(await self.tools['list_documents'].run()).content
        f=lambda k:'\n'.join(f"- {x['doc_id']} | {x['doc_title']}" for x in d.get(k) or [])
        self.ids={t:{x['doc_id'] for x in d.get(k) or []} for t,k in(('search_documents','workspace_documents'),('search_knowledge','knowledge_documents'))}
        h=self.query_prompt.replace("- Dữ liệu CIC, T24",RULE+"- Dữ liệu CIC, T24",1)
        h=h.replace('{"tool": "search_documents", "query": "..."}','{"tool": "search_documents", "query": "...", "doc_id": "... hoặc null"}')
        assert h!=self.query_prompt
        self.query_prompt=h+"\n\nDANH MỤC HỒ SƠ (`search_documents`):\n"+f('workspace_documents')+"\n\nDANH MỤC TRI THỨC (`search_knowledge`):\n"+f('knowledge_documents')
    async def _chat(self,trace,name,messages):
        r=await super()._chat(trace,name,messages)
        if name=='rag_write_queries':
            from app.modules.investigation.agent.parser import extract_json_object
            self.map={}
            for x in ((extract_json_object(r.content) or {}).get('queries') or []):
                if isinstance(x,dict): self.map[(x.get('tool'),str(x.get('query') or '').strip())]=str(x.get('doc_id') or '')
        return r
    async def _run_tool(self,trace,state,name,args):
        d=self.map.get((name,args.get('query')))
        if d and d in self.ids.get(name,()): args={**args,'doc_id':d}
        return await super()._run_tool(trace,state,name,args)
async def main(kind,groups):
    out=SP/f'diag_{kind}_{groups}.jsonl'; rag=(V2 if kind.startswith('v2') else B.OneRoundRag)(ds.workspace_ref.workspace_id)
    if kind.startswith('v2'): await rag._catalog()
    jc=J.LLMJudgeClient(s); res={}
    with out.open('w',encoding='utf-8') as fh:
        for q in [q for q in ds.questions if q.group in groups]:
            t=TraceRecord(question_id=q.id,group=q.group,run_idx=0,question=q.question,workspace_id=ds.workspace_ref.workspace_id,started_at=datetime.now(UTC).isoformat())
            a=time.perf_counter()
            try: await rag.answer(t)
            except Exception as e: print(q.id,'LOI',str(e)[:200]); continue
            t.total_client_ms=(time.perf_counter()-a)*1000
            x=None
            for _ in range(3):
                x=await jc.call_judge(metric_id='J1',model=s.judge_primary_model,user_payload=J._build_j1_payload(q,t,None),use_cache=False,score_ctx=J.j1_score_ctx(q))
                if x.score is not None: break
            res[q.id]=x.score; fh.write(json.dumps({'id':q.id,'j1':x.score,'trace':json.loads(t.model_dump_json())},ensure_ascii=False)+'\n'); fh.flush()
            sc=[c for c in t.tool_calls if c.tool_name.startswith('search')]
            print(q.id,x.score,x.error or '',[( 'doc' if 'doc_id' in c.arguments else '-') for c in sc],flush=True)
    for G in groups:
        v=[b for a,b in res.items() if a[0]==G and b is not None]; print(kind,G,'TB %.4f n=%d'%(st.mean(v),len(v)))
asyncio.run(main(sys.argv[1],sys.argv[2]))
