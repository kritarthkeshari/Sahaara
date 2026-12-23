import type { ReactNode } from "react";

// A table. On a phone each row turns into a small card: the first cell is its title, and
// every other cell shows its column's name (data-label, see ui.css), so nobody has to
// scroll sideways. Without `heads` it is a short list of pairs, and stays a table.

type Props = {
  heads?: string[];
  rows: { key: string; cells: ReactNode[] }[];
  numbers?: boolean; // every column after the first holds numbers, lined up on the right
};

export function Table({ heads = [], rows, numbers }: Props) {
  return (
    <div className={numbers ? "table-wrap numbers" : "table-wrap"}>
      <table>
        {heads.length > 0 && <thead><tr>{heads.map((h) => <th key={h}>{h}</th>)}</tr></thead>}
        <tbody>
          {rows.map(({ key, cells }) => (
            <tr key={key}>
              {cells.map((cell, i) => <td key={i} data-label={heads[i]}><div>{cell}</div></td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
