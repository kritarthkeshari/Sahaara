// Words in two languages, written as "हिंदी · English". Each language is a piece of its own:
// on a phone the two stand on separate lines, so a line never breaks in the middle of one.
// Text without a " · " comes out as it went in.
export function Bilingual({ children }: { children: string }) {
  const middle = children.indexOf(" · ");
  if (middle < 0) return children;
  return (
    <span className="bilingual">
      <span lang="hi">{children.slice(0, middle)}</span>
      <i> · </i>
      <span lang="en">{children.slice(middle + 3)}</span>
    </span>
  );
}
