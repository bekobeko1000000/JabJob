interface Option {
  id: number | string;
  name: string;
}

export function Chips({
  options,
  value,
  onChange,
  multiple = true,
}: {
  options: Option[];
  value: (number | string)[];
  onChange: (v: (number | string)[]) => void;
  multiple?: boolean;
}) {
  const toggle = (id: number | string) => {
    if (!multiple) return onChange(value.includes(id) ? [] : [id]);
    onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id]);
  };
  return (
    <div className="chips">
      {options.map((o) => (
        <button
          type="button"
          key={o.id}
          className={'chip' + (value.includes(o.id) ? ' on' : '')}
          onClick={() => toggle(o.id)}
        >
          {o.name}
        </button>
      ))}
    </div>
  );
}

export function Tag({ children, tone }: { children: React.ReactNode; tone?: 'good' | 'warn' | 'muted' | 'info' }) {
  return <span className={'tag' + (tone ? ' ' + tone : '')}>{children}</span>;
}
