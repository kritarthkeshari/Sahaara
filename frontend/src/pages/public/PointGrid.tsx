import type { Point } from "./copy";

// A grid of cards with an icon, a title and a line of text, all the same height.
export default function PointGrid({ points }: { points: Point[] }) {
  return (
    <ul className="points">
      {points.map(({ icon: Icon, title, text }) => (
        <li key={title} className="card">
          <span className="icon-tile"><Icon aria-hidden="true" /></span>
          <h3>{title}</h3>
          <p>{text}</p>
        </li>
      ))}
    </ul>
  );
}
