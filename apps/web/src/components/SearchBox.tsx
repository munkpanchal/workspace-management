import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";

/** Submits on Enter so each keystroke does not rewrite the URL or hit the API. */
export function SearchBox({ value, onSearch, label }: { value: string | undefined; onSearch: (q: string | undefined) => void; label: string }) {
  return (
    <form
      key={value ?? ""}
      role="search"
      className="flex gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        const raw = new FormData(e.currentTarget).get("q");
        const q = typeof raw === "string" ? raw.trim() : "";
        onSearch(q === "" ? undefined : q);
      }}
    >
      <Input name="q" defaultValue={value ?? ""} placeholder="Search" aria-label={label} className="w-64" />
      <Button type="submit" variant="outline">
        Search
      </Button>
    </form>
  );
}
