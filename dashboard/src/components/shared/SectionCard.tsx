import { cn } from "@/lib/utils";

type Props = {
  title?: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  icon?: React.ElementType;
  children: React.ReactNode;
  className?: string;
  bodyClassName?: string;
  contentPadding?: boolean;
};

export function SectionCard({
  title,
  description,
  actions,
  icon: Icon,
  children,
  className,
  bodyClassName,
  contentPadding = true,
}: Props) {
  const hasHeader = title || description || actions;
  return (
    <section className={cn("overflow-hidden rounded-xl border bg-card shadow-sm", className)}>
      {hasHeader ? (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border/60 px-5 py-4">
          <div className="flex items-start gap-3">
            {Icon ? (
              <span className="mt-0.5 flex h-8 w-8 items-center justify-center rounded-lg bg-muted text-muted-foreground">
                <Icon className="h-4 w-4" strokeWidth={1.75} />
              </span>
            ) : null}
            <div className="space-y-0.5">
              {title ? <h2 className="text-sm font-semibold tracking-tight">{title}</h2> : null}
              {description ? <p className="text-xs text-muted-foreground">{description}</p> : null}
            </div>
          </div>
          {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
        </div>
      ) : null}
      <div className={cn(contentPadding && "p-5", bodyClassName)}>{children}</div>
    </section>
  );
}
