export function Chip({ label }: { label: string }) {
  return <span className="chip">{label}</span>;
}

export function ChipList({ items }: { items: string[] }) {
  return (
    <div className="flex flex-wrap gap-1 mt-1">
      {items.map((item) => <Chip key={item} label={item} />)}
    </div>
  );
}
