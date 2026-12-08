import type { OcrTableCellOut, OcrTableOut } from '@shared/index'

interface OcrTableProps {
  table: OcrTableOut
  /** Rê chuột / bấm một ô; `null` khi rời bảng */
  onHoverCell: (cell: OcrTableCellOut | null) => void
  onSelectCell: (cell: OcrTableCellOut) => void
}

const cellKey = (row: number, col: number) => `${row}:${col}`

/** Dựng bảng từ `cells` (giữ ô gộp). Nội dung ô luôn là text thuần, không chèn HTML. */
export function OcrTable({ table, onHoverCell, onSelectCell }: OcrTableProps) {
  const cells = new Map<string, OcrTableCellOut>()
  const covered = new Set<string>()
  for (const cell of table.cells) {
    cells.set(cellKey(cell.row, cell.col), cell)
    for (let r = cell.row; r < cell.row + cell.row_span; r++) {
      for (let c = cell.col; c < cell.col + cell.col_span; c++) {
        if (r !== cell.row || c !== cell.col) covered.add(cellKey(r, c))
      }
    }
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-xs text-body" onMouseLeave={() => onHoverCell(null)}>
        <tbody>
          {Array.from({ length: table.n_rows }, (_, row) => (
            <tr key={row}>
              {Array.from({ length: table.n_cols }, (_, col) => {
                const key = cellKey(row, col)
                if (covered.has(key)) return null
                const cell = cells.get(key)
                if (!cell) return <td key={key} className="border border-line px-1.5 py-1" />
                return (
                  <td
                    key={key}
                    rowSpan={cell.row_span}
                    colSpan={cell.col_span}
                    onMouseEnter={() => onHoverCell(cell)}
                    onClick={(e) => {
                      e.stopPropagation()
                      onSelectCell(cell)
                    }}
                    className="cursor-pointer border border-line px-1.5 py-1 align-top hover:bg-amber-100"
                  >
                    {cell.text}
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
