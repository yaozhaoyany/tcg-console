export type Category = "补充包" | "构筑" | "数字盒" | "扩展";

type Product = {
  code: string;
  type: Category;
  day: string;
  g: { id: string };
};

export function timeline<T extends Product>(items: T[]) {
  const months = new Map<string, T[][]>();
  const groups = new Map<string, T[][]>();
  // A month-only date belongs after known dates, never on the first day.
  const ordered = [...items].sort((a, b) =>
    (a.day.length === 7 ? a.day + "-99" : a.day).localeCompare(b.day.length === 7 ? b.day + "-99" : b.day)
  );
  for (const item of ordered) {
    const month = item.day.slice(0, 7);
    if (!months.has(month)) months.set(month, []);
    const game = item.g.id.split("_")[0];
    let code = item.code.toUpperCase().replace(/-/g, "");
    if (game === "op") code = code.replace(/^(OP|EB|ST)C(?=\d)/, "$1");
    const key = [month, game, item.type, code].join(":");
    const candidates = groups.get(key) || [];
    const match = code && candidates.find(group => group.every(p => p.g.id !== item.g.id));
    if (match) match.push(item);
    else {
      const group = [item];
      months.get(month)!.push(group);
      candidates.push(group);
      groups.set(key, candidates);
    }
  }
  return [...months];
}
