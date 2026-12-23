import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes } from "react";
import { Link, type LinkProps } from "react-router";

// Every button, and every link that looks like one, so they all share the same height,
// shape and colours (styles/ui.css).
//   primary    the main action of a page or card: dark
//   secondary  any other action: white with a thin border
//   ghost      a quiet action inside a row, such as Edit
//   danger     calling for help, and answering an SOS

type Look = {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  icon?: LucideIcon;
};

const look = ({ variant = "secondary", size = "md" }: Look, extra = "") =>
  `btn btn-${variant} btn-${size} ${extra}`.trim();

export function Button({ variant, size, icon: Icon, className, children, type = "button", ...rest }:
  Look & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type={type} className={look({ variant, size }, className)} {...rest}>
      {Icon && <Icon aria-hidden="true" />}
      {children}
    </button>
  );
}

export function ButtonLink({ variant, size, icon: Icon, className, children, ...rest }: Look & LinkProps) {
  return (
    <Link className={look({ variant, size }, className as string)} {...rest}>
      {Icon && <Icon aria-hidden="true" />}
      {children}
    </Link>
  );
}
