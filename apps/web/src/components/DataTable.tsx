import {
  createColumnHelper,
  rowSortingFeature,
  rowPaginationFeature,
  tableFeatures,
  useTable,
  type ColumnDef,
  type RowData,
  type SortingState,
} from "@tanstack/react-table";
import { Button } from "@workspace/ui/components/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table";
import type { ReactNode } from "react";

import { EmptyState } from "./EmptyState";

const features = tableFeatures({ rowSortingFeature, rowPaginationFeature });

export function columnHelper<T extends RowData>() {
  return createColumnHelper<typeof features, T>();
}

export type Column<T extends RowData> = ColumnDef<typeof features, T>;

interface Props<T extends RowData> {
  columns: Column<T>[];
  data: T[];
  total: number;
  /** All of page, limit and sort come from the URL, so back/forward and links just work. */
  page: number;
  limit: number;
  sort: string | undefined;
  onPageChange: (page: number) => void;
  onSortChange: (sort: string | undefined) => void;
  empty: ReactNode;
  isFetching?: boolean;
}

const NO_ROWS: never[] = [];

/** "-name" is descending, "name" ascending: the same strings the API accepts. */
export function sortingFromParam(sort: string | undefined): SortingState {
  if (!sort) return [];
  return [{ id: sort.replace(/^-/, ""), desc: sort.startsWith("-") }];
}

export function paramFromSorting(sorting: SortingState): string | undefined {
  const first = sorting[0];
  return first ? `${first.desc ? "-" : ""}${first.id}` : undefined;
}

export function DataTable<T extends RowData>({
  columns,
  data,
  total,
  page,
  limit,
  sort,
  onPageChange,
  onSortChange,
  empty,
  isFetching,
}: Props<T>) {
  const sorting = sortingFromParam(sort);
  const table = useTable({
    features,
    columns,
    data: data.length ? data : (NO_ROWS as T[]),
    rowCount: total,
    manualPagination: true,
    manualSorting: true,
    state: { sorting, pagination: { pageIndex: page - 1, pageSize: limit } },
    onSortingChange: (updater) => {
      const next = typeof updater === "function" ? updater(sorting) : updater;
      onSortChange(paramFromSorting(next));
    },
  });

  if (total === 0 && !isFetching) return <>{empty}</>;
  const lastPage = Math.max(1, Math.ceil(total / limit));

  return (
    <div className="space-y-3" aria-busy={isFetching}>
      <div className="glass overflow-hidden rounded-2xl px-2">
        <Table>
          <TableHeader>
            {table.getHeaderGroups().map((group) => (
              <TableRow key={group.id}>
                {group.headers.map((header) => {
                  const canSort = header.column.getCanSort();
                  const dir = header.column.getIsSorted();
                  return (
                    <TableHead
                      key={header.id}
                      aria-sort={dir === "asc" ? "ascending" : dir === "desc" ? "descending" : undefined}
                    >
                      {header.isPlaceholder ? null : canSort ? (
                        <button
                          type="button"
                          className="inline-flex items-center gap-1 text-xs font-medium tracking-wide uppercase hover:text-foreground"
                          onClick={header.column.getToggleSortingHandler()}
                        >
                          <table.FlexRender header={header} />
                          <span aria-hidden="true" className="text-xs text-muted-foreground">
                            {dir === "asc" ? "▲" : dir === "desc" ? "▼" : ""}
                          </span>
                        </button>
                      ) : (
                        <table.FlexRender header={header} />
                      )}
                    </TableHead>
                  );
                })}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.map((row) => (
              <TableRow key={row.id}>
                {row.getAllCells().map((cell) => (
                  <TableCell key={cell.id}>
                    <table.FlexRender cell={cell} />
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>
          Page {page} of {lastPage} ({total} total)
        </span>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => { onPageChange(page - 1); }}>
            Previous
          </Button>
          <Button variant="outline" size="sm" disabled={page >= lastPage} onClick={() => { onPageChange(page + 1); }}>
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}

export { EmptyState };
