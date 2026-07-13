import { Copy, Download, FileJson, Minus, PackageOpen, Upload, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { useRealtimeInvalidation } from "@/hooks/useRealtimeInvalidation";
import { toast } from "sonner";
import api from "@/api/client";
import { useTelegramPreview } from "@/context/TelegramPreviewContext";
import {
  PageShell,
  SectionCard,
  EmptyState,
  PaginationBar,
  StatusBadge,
  useConfirm,
  type StatusTone,
} from "@/components/shared";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Textarea } from "@/components/ui/textarea";

type StockRow = {
  product_id: number;
  product_name: string;
  available: number;
  delivery_format?: "text" | "json_file";
};

type InvItem = {
  id: number;
  product_id: number;
  product_name?: string;
  payload: string;
  status: string;
};

type WithdrawResult = {
  removed: number;
  product_id: number;
  product_name: string;
  delivery_format?: "text" | "json_file";
  export_content?: string;
  export_filename?: string | null;
  items: { id: number; payload: string }[];
  at: string;
};

function downloadExport(content: string, filename: string) {
  const type = filename.endsWith(".json") ? "application/json" : "text/plain";
  const blob = new Blob([content], { type: `${type};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

const statusMeta: Record<string, { label: string; tone: StatusTone }> = {
  available: { label: "Còn hàng", tone: "success" },
  sold: { label: "Đã bán", tone: "secondary" },
  reserved: { label: "Đang giữ", tone: "warning" },
  held: { label: "Đang giữ", tone: "warning" },
};

function showWithdrawResult(result: WithdrawResult) {
  const preview = (result.export_content || result.items.map((i) => i.payload).join("\n")).slice(0, 120);
  const kind =
    result.delivery_format === "json_file"
      ? "file JSON"
      : result.removed > 1
        ? "file .txt"
        : "mã text";
  toast.success(`Đã rút ${result.removed} — ${result.product_name} (${kind})`, {
    description: preview.length >= 120 ? `${preview}…` : preview,
    duration: 8000,
  });
}

const PAGE_SIZE = 50;

export default function InventoryPage() {
  const confirm = useConfirm();
  const { refresh } = useTelegramPreview();
  const [items, setItems] = useState<InvItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [stock, setStock] = useState<StockRow[]>([]);
  const [productId, setProductId] = useState<string>("");
  const [lines, setLines] = useState("");
  const [jsonFileItems, setJsonFileItems] = useState<string[]>([]);
  const [jsonFileNames, setJsonFileNames] = useState<string[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [withdrawQty, setWithdrawQty] = useState(1);
  const [filterProduct, setFilterProduct] = useState<string>("all");
  const [lastWithdraw, setLastWithdraw] = useState<WithdrawResult | null>(null);

  const load = useCallback(() => {
    const params: Record<string, string | number> = { page, limit: PAGE_SIZE };
    if (filterProduct !== "all") params.product_id = filterProduct;
    api.get("/inventory", { params }).then((r) => {
      setItems(r.data.items);
      setTotal(r.data.total);
    });
  }, [filterProduct, page]);

  const loadStock = useCallback(() => api.get("/inventory/stock-summary").then((r) => setStock(r.data)), []);

  const reloadAll = useCallback(() => {
    load();
    loadStock();
  }, [load, loadStock]);

  useEffect(() => {
    reloadAll();
  }, [reloadAll]);

  useRealtimeInvalidation(["inventory", "products"], reloadAll);

  useEffect(() => {
    setPage(1);
  }, [filterProduct]);

  const ingestJsonFiles = async (files: File[]) => {
    const jsonFiles = files.filter(
      (f) => f.name.toLowerCase().endsWith(".json") || f.type === "application/json",
    );
    if (!jsonFiles.length) {
      toast.error("Chỉ chấp nhận file .json");
      return;
    }
    try {
      const pairs = await Promise.all(
        jsonFiles.map(async (file) => ({ name: file.name, text: await file.text() })),
      );
      setJsonFileItems((prev) => [...prev, ...pairs.map((p) => p.text)]);
      setJsonFileNames((prev) => [...prev, ...pairs.map((p) => p.name)]);
      toast.success(`Đã thêm ${pairs.length} file JSON — tự tách theo accounts[] hoặc 1 acc/file`);
    } catch {
      toast.error("Không đọc được file JSON");
    }
  };

  const onDropFiles = (e: DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    if (!productId) {
      toast.error("Chọn sản phẩm trước");
      return;
    }
    void ingestJsonFiles(Array.from(e.dataTransfer.files));
  };

  const removeJsonFile = (index: number) => {
    setJsonFileItems((prev) => prev.filter((_, i) => i !== index));
    setJsonFileNames((prev) => prev.filter((_, i) => i !== index));
  };

  const clearJsonFiles = () => {
    setJsonFileItems([]);
    setJsonFileNames([]);
  };

  const onUpload = async () => {
    if (!productId) {
      toast.error("Chọn sản phẩm");
      return;
    }
    const hasFiles = jsonFileItems.length > 0;
    const hasText = lines.trim().length > 0;
    if (!hasFiles && !hasText) {
      toast.error("Nhập mã hoặc kéo thả file JSON");
      return;
    }
    const { data } = await api.post("/inventory/upload", {
      product_id: Number(productId),
      ...(hasFiles ? { items: jsonFileItems } : {}),
      ...(hasText ? { content: lines } : {}),
    });
    toast.success(`Đã thêm ${data.uploaded} tài khoản vào kho`);
    setLines("");
    clearJsonFiles();
    reloadAll();
    refresh();
  };

  const applyWithdrawResult = (data: Omit<WithdrawResult, "at">) => {
    const result: WithdrawResult = { ...data, at: new Date().toISOString() };
    setLastWithdraw(result);
    showWithdrawResult(result);
  };

  const copyWithdrawn = async () => {
    if (!lastWithdraw?.items.length) return;
    const text = lastWithdraw.export_content || lastWithdraw.items.map((i) => i.payload).join("\n");
    await navigator.clipboard.writeText(text);
    toast.success("Đã copy nội dung rút kho");
  };

  const downloadWithdrawn = () => {
    if (!lastWithdraw?.export_content || !lastWithdraw.export_filename) return;
    downloadExport(lastWithdraw.export_content, lastWithdraw.export_filename);
    toast.success(`Đã tải ${lastWithdraw.export_filename}`);
  };

  const onWithdraw = async () => {
    if (!productId) {
      toast.error("Chọn sản phẩm");
      return;
    }
    try {
      const { data } = await api.post("/inventory/withdraw", {
        product_id: Number(productId),
        quantity: withdrawQty,
      });
      applyWithdrawResult(data);
      reloadAll();
      refresh();
    } catch (e: unknown) {
      toast.error(
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || "Rút kho thất bại",
      );
    }
  };

  const onDelete = async (item: InvItem) => {
    const ok = await confirm({
      title: "Xóa mã khỏi kho?",
      description: "Mã này sẽ bị xóa vĩnh viễn và không thể khôi phục.",
      confirmLabel: "Xóa",
      destructive: true,
    });
    if (!ok) return;
    await api.delete(`/inventory/${item.id}`);
    toast.success("Đã xóa mã khỏi kho");
    reloadAll();
    refresh();
  };

  const onWithdrawOne = async (item: InvItem) => {
    try {
      const { data } = await api.post("/inventory/withdraw", {
        product_id: item.product_id,
        item_ids: [item.id],
      });
      applyWithdrawResult(data);
      reloadAll();
      refresh();
    } catch (e: unknown) {
      toast.error(
        (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail || "Rút kho thất bại",
      );
    }
  };

  const selectedProduct = stock.find((s) => String(s.product_id) === productId);
  const selectedStock = selectedProduct?.available;
  const isJsonProduct = selectedProduct?.delivery_format === "json_file";

  useEffect(() => {
    if (!isJsonProduct) {
      setJsonFileItems([]);
      setJsonFileNames([]);
    }
  }, [isJsonProduct]);

  return (
    <PageShell title="Kho hàng">
      {stock.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {stock.map((s) => (
            <div key={s.product_id} className="rounded-xl border bg-card p-4 shadow-sm">
              <p className="truncate text-sm font-medium" title={s.product_name}>
                {s.product_name}
              </p>
              <p className="mt-1 text-2xl font-semibold tracking-tight text-success tnum">{s.available}</p>
              <p className="text-xs text-muted-foreground">còn trong kho</p>
            </div>
          ))}
        </div>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <SectionCard
          title="Thêm kho"
          description={
            isJsonProduct
              ? "Kéo thả nhiều file .json (mỗi file 1 acc) hoặc dán nội dung · nhiều block cách nhau bởi ---"
              : "Mỗi dòng là một tài khoản / mã"
          }
          icon={Upload}
        >
          <div className="space-y-4">
            <div className="space-y-2">
              <Label>Sản phẩm</Label>
              <Select value={productId} onValueChange={setProductId}>
                <SelectTrigger>
                  <SelectValue placeholder="Chọn sản phẩm" />
                </SelectTrigger>
                <SelectContent>
                  {stock.map((p) => (
                    <SelectItem key={p.product_id} value={String(p.product_id)}>
                      {p.product_name} ({p.available} tồn)
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            {isJsonProduct ? (
              <div className="space-y-2">
                <Label>File JSON</Label>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".json,application/json"
                  multiple
                  className="hidden"
                  onChange={(e) => {
                    const picked = Array.from(e.target.files ?? []);
                    if (picked.length) void ingestJsonFiles(picked);
                    e.target.value = "";
                  }}
                />
                <div
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click();
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragOver(true);
                  }}
                  onDragLeave={() => setDragOver(false)}
                  onDrop={onDropFiles}
                  onClick={() => fileInputRef.current?.click()}
                  className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-4 py-8 text-center transition-colors ${
                    dragOver
                      ? "border-primary bg-primary/5"
                      : "border-muted-foreground/25 hover:border-primary/50 hover:bg-muted/40"
                  }`}
                >
                  <FileJson className="h-8 w-8 text-muted-foreground" />
                  <p className="text-sm font-medium">Kéo thả nhiều file .json vào đây</p>
                  <p className="max-w-sm text-xs text-muted-foreground">
                    File bundle <code className="rounded bg-muted px-1">accounts[]</code> (Kiro/AWS) — tự tách
                    từng acc; giao/rút gộp lại 1 file
                  </p>
                </div>
                {jsonFileNames.length > 0 ? (
                  <div className="rounded-lg border bg-muted/30 p-3">
                    <div className="mb-2 flex items-center justify-between gap-2">
                      <p className="text-sm font-medium">
                        {jsonFileNames.length} file đã chọn
                      </p>
                      <Button type="button" variant="ghost" size="sm" onClick={clearJsonFiles}>
                        Xóa tất cả
                      </Button>
                    </div>
                    <ul className="max-h-36 space-y-1 overflow-auto text-xs">
                      {jsonFileNames.map((name, i) => (
                        <li key={`${name}-${i}`} className="flex items-center justify-between gap-2 rounded bg-background px-2 py-1">
                          <span className="truncate font-mono" title={name}>
                            {name}
                          </span>
                          <button
                            type="button"
                            className="shrink-0 text-muted-foreground hover:text-foreground"
                            onClick={() => removeJsonFile(i)}
                            aria-label={`Xóa ${name}`}
                          >
                            <X className="h-3.5 w-3.5" />
                          </button>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}
              </div>
            ) : null}
            <div className="space-y-2">
              <Label>{isJsonProduct ? "Hoặc dán JSON / text" : "Danh sách tài khoản"}</Label>
              <Textarea
                rows={isJsonProduct ? 8 : 6}
                className="font-mono text-xs"
                placeholder={
                  isJsonProduct
                    ? '{\n  "exportedAt": "...",\n  "count": 6,\n  "accounts": [ { "username": "...", "connection": { ... } } ]\n}'
                    : "email|password\nuser:pass"
                }
                value={lines}
                onChange={(e) => setLines(e.target.value)}
              />
            </div>
            <Button onClick={onUpload} disabled={jsonFileItems.length === 0 && !lines.trim()}>
              <Upload className="h-4 w-4" />
              Thêm vào kho
            </Button>
          </div>
        </SectionCard>

        <SectionCard
          title="Rút kho"
          description={
            isJsonProduct
              ? "Rút N acc → 1 file {count}accounts-HH-MM.json"
              : "Rút 1 acc → copy dòng · rút nhiều → file .txt"
          }
          icon={Minus}
        >
          <div className="space-y-4">
            <div className="space-y-2">
              <Label>Sản phẩm</Label>
              <Select value={productId} onValueChange={setProductId}>
                <SelectTrigger>
                  <SelectValue placeholder="Chọn sản phẩm" />
                </SelectTrigger>
                <SelectContent>
                  {stock.map((p) => (
                    <SelectItem key={p.product_id} value={String(p.product_id)}>
                      {p.product_name} ({p.available} tồn)
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-2">
              <Label>Số lượng rút {selectedStock != null ? `(tối đa ${selectedStock})` : ""}</Label>
              <Input
                type="number"
                min={1}
                max={selectedStock ?? 9999}
                value={withdrawQty}
                onChange={(e) => setWithdrawQty(Math.max(1, Number(e.target.value) || 1))}
              />
            </div>
            <Button variant="outline" onClick={onWithdraw}>
              <Minus className="h-4 w-4" />
              Rút khỏi kho
            </Button>
          </div>
        </SectionCard>
      </div>

      {lastWithdraw ? (
        <div className="rounded-xl border border-success/40 bg-success/10 p-5">
          <div className="mb-3 flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="font-medium">Vừa rút khỏi kho</p>
              <p className="mt-1 text-sm text-muted-foreground">
                <strong className="text-foreground">{lastWithdraw.product_name}</strong> · {lastWithdraw.removed} mã ·{" "}
                {new Date(lastWithdraw.at).toLocaleString("vi-VN")}
              </p>
            </div>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={copyWithdrawn}>
                <Copy className="h-4 w-4" />
                Copy
              </Button>
              {lastWithdraw.export_filename ? (
                <Button variant="outline" size="sm" onClick={downloadWithdrawn}>
                  <Download className="h-4 w-4" />
                  Tải {lastWithdraw.export_filename}
                </Button>
              ) : null}
            </div>
          </div>
          <pre className="max-h-48 overflow-auto rounded-lg border bg-background/60 p-3 font-mono text-xs leading-relaxed">
            {lastWithdraw.export_content || lastWithdraw.items.map((i) => i.payload).join("\n")}
          </pre>
        </div>
      ) : null}

      <SectionCard
        title="Danh sách kho"
        contentPadding={false}
        actions={
          <Select value={filterProduct} onValueChange={setFilterProduct}>
            <SelectTrigger className="h-9 w-[200px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Tất cả sản phẩm</SelectItem>
              {stock.map((p) => (
                <SelectItem key={p.product_id} value={String(p.product_id)}>
                  {p.product_name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        }
      >
        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-16">ID</TableHead>
              <TableHead>Sản phẩm</TableHead>
              <TableHead>Nội dung</TableHead>
              <TableHead>Trạng thái</TableHead>
              <TableHead className="w-32" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={5} className="p-0">
                  <EmptyState
                    icon={PackageOpen}
                    title="Kho trống"
                    description="Thêm tài khoản hoặc mã ở mục Thêm kho phía trên để bắt đầu bán."
                  />
                </TableCell>
              </TableRow>
            ) : (
              items.map((i) => {
                const meta = statusMeta[i.status] ?? { label: i.status, tone: "secondary" as StatusTone };
                return (
                  <TableRow key={i.id}>
                    <TableCell className="font-mono text-sm text-muted-foreground">{i.id}</TableCell>
                    <TableCell>{i.product_name || i.product_id}</TableCell>
                    <TableCell className="max-w-md truncate font-mono text-xs">{i.payload}</TableCell>
                    <TableCell>
                      <StatusBadge tone={meta.tone}>{meta.label}</StatusBadge>
                    </TableCell>
                    <TableCell>
                      {i.status === "available" ? (
                        <div className="flex justify-end gap-1">
                          <Button variant="outline" size="sm" onClick={() => onWithdrawOne(i)}>
                            Rút
                          </Button>
                          <Button variant="ghost" size="sm" className="text-destructive hover:text-destructive" onClick={() => onDelete(i)}>
                            Xóa
                          </Button>
                        </div>
                      ) : null}
                    </TableCell>
                  </TableRow>
                );
              })
            )}
          </TableBody>
        </Table>
        {total > 0 ? (
          <PaginationBar
            total={total}
            page={page}
            pageSize={PAGE_SIZE}
            onPageChange={setPage}
            unit="mã"
            className="border-t px-4 py-3"
          />
        ) : null}
      </SectionCard>
    </PageShell>
  );
}
