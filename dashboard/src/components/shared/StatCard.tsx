import { cn } from "@/lib/utils";

type Props = {
  title: string;
  value: string;
  icon: React.ElementType;
  hint?: string;
  className?: string;
};

export function StatCard({ title, value, icon: Icon, hint, className }: Props) {
  return (
    <div
      className={cn(
        "group rounded-xl border bg-card p-5 shadow-sm transition-all duration-200 hover:shadow-md",
        className,
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm text-muted-foreground">{title}</p>
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/10 text-primary transition-colors group-hover:bg-primary/15">
          <Icon className="h-[18px] w-[18px]" strokeWidth={1.75} />
        </span>
      </div>
      <p className="mt-2 text-xl font-semibold tracking-tight tnum sm:text-2xl">{value}</p>
      {hint ? <p className="mt-1 text-xs text-muted-foreground">{hint}</p> : null}
    </div>
  );
}
