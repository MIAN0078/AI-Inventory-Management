"use client";

import {
  Activity, AlertCircle, AlertTriangle, ArrowDownRight, ArrowUpRight,
  BarChart3, BrainCircuit, Bell, Boxes, CalendarDays, Check,
  ChevronDown, ChevronLeft, ChevronRight, Download, LayoutDashboard,
  LogOut, Menu, MoreHorizontal, Package, Plus, Search, Settings,
  SlidersHorizontal, Sparkles, Truck, X,
} from "lucide-react";
import { escapeCsvCell } from "@/lib/csv.mjs";
import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  adjustStock, createProduct, deleteProduct, getCurrentUser,
  getInventorySummary, listProducts, listStockMovements,
  InventorySummary, Product, ProductInput, StockHistoryItem,
  StockMovement, SessionResponse, setupAdmin, signIn,
  signOut as signOutRequest, updateProduct, User,
  listSuppliers, createSupplier, updateSupplier, deactivateSupplier,
  listPurchaseOrders, createPurchaseOrder, updatePurchaseOrderStatus,
  receivePurchaseOrderItem, Supplier, SupplierInput,
  PurchaseOrder, PurchaseOrderInput,
} from "@/lib/api";
import { InventoryOverviewChart, TopProductsChart } from "@/components/dashboard-charts";
import ForecastingPage from "@/components/forecasting-page";

const currency = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", maximumFractionDigits: 2,
});
const shortCurrency = new Intl.NumberFormat("en-US", {
  style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1,
});
const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong. Please try again.";

function useEscapeToClose(onClose: () => void) {
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", listener);
    return () => window.removeEventListener("keydown", listener);
  }, [onClose]);
}

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <span className="brand-mark"><Boxes size={20} strokeWidth={2.2} /></span>
      {!compact && (
        <span className="min-w-0">
          <span className="block text-[16px] font-semibold tracking-[-.04em] text-white">
            stockwise<span className="text-blue-400">.</span>
          </span>
          <span className="mt-0.5 block text-[9px] font-semibold uppercase tracking-[.18em] text-slate-500">
            Inventory workspace
          </span>
        </span>
      )}
    </div>
  );
}

function SignIn({ onAuthenticated }: { onAuthenticated: (result: SessionResponse) => void }) {
  const [setup, setSetup] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onAuthenticated(setup ? await setupAdmin(email, password) : await signIn(email, password));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="signin-shell">
      <div className="signin-brand"><Brand /></div>
      <section className="signin-card">
        <div className="mb-8 grid h-12 w-12 place-items-center rounded-2xl bg-blue-50 text-blue-700">
          <Boxes size={23} />
        </div>
        <p className="eyebrow">{setup ? "Workspace setup" : "Welcome back"}</p>
        <h1 className="mt-2 text-[28px] font-semibold tracking-[-.04em] text-slate-950">
          {setup ? "Create your admin account" : "Sign in to Stockwise"}
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-500">
          {setup
            ? "Set up the first administrator for your inventory workspace."
            : "Manage your inventory with clarity and confidence."}
        </p>
        <form onSubmit={submit} className="mt-8 space-y-5">
          <label className="form-label">
            Email address
            <input autoComplete="email" type="email" required value={email}
              onChange={event => setEmail(event.target.value)}
              className="form-control" placeholder="you@company.com" />
          </label>
          <label className="form-label">
            Password
            <input autoComplete={setup ? "new-password" : "current-password"}
              type="password" required minLength={setup ? 12 : 1}
              value={password} onChange={event => setPassword(event.target.value)}
              className="form-control"
              placeholder={setup ? "At least 12 characters" : "Enter your password"} />
          </label>
          {error && <p role="alert" className="alert-error">{error}</p>}
          <button disabled={busy} className="button-primary w-full">
            {busy ? "Please wait..." : setup ? "Create administrator" : "Sign in"}
          </button>
        </form>
        <button onClick={() => { setSetup(!setup); setError(""); }}
          className="mt-6 w-full text-center text-sm font-medium text-blue-700 hover:text-blue-800">
          {setup ? "Already set up? Sign in" : "First time here? Create the initial admin"}
        </button>
      </section>
      <p className="signin-foot">Secure inventory operations · Stockwise</p>
    </main>
  );
}

function DialogFrame({
  title, eyebrow, onClose, children, width = "max-w-xl",
}: {
  title: string; eyebrow: string; onClose: () => void;
  children: React.ReactNode; width?: string;
}) {
  useEscapeToClose(onClose);
  const panelRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const panel = panelRef.current;
    const focusable = () =>
      panel?.querySelectorAll<HTMLElement>(
        'a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])',
      ) ?? [];

    (panel?.querySelector<HTMLElement>("[autofocus]") ?? focusable()[0])?.focus();

    function keepFocusInside(event: KeyboardEvent) {
      if (event.key !== "Tab") return;
      const items = focusable();
      if (!items.length) {
        event.preventDefault();
        panel?.focus();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      if (event.shiftKey && (document.activeElement === first || !panel?.contains(document.activeElement))) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (document.activeElement === last || !panel?.contains(document.activeElement))) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", keepFocusInside);
    return () => {
      document.removeEventListener("keydown", keepFocusInside);
      previous?.focus();
    };
  }, []);

  return (
    <div className="dialog-backdrop"
      onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
      <section ref={panelRef} tabIndex={-1} role="dialog" aria-modal="true"
        aria-labelledby="dialog-title" className={`dialog-panel ${width}`}>
        <div className="flex items-start justify-between border-b border-slate-100 px-6 py-5 sm:px-7">
          <div>
            <p className="eyebrow">{eyebrow}</p>
            <h2 id="dialog-title" className="mt-1 text-xl font-semibold tracking-tight text-slate-950">
              {title}
            </h2>
          </div>
          <button onClick={onClose} aria-label="Close dialog" className="icon-button">
            <X size={18} />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}

function ProductDialog({
  product, onClose, onSave,
}: {
  product: Product | null; onClose: () => void;
  onSave: (input: ProductInput) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const input: ProductInput = {
      sku: String(form.get("sku") ?? "").trim(),
      name: String(form.get("name") ?? "").trim(),
      category: String(form.get("category") ?? "").trim() || null,
      description: String(form.get("description") ?? "").trim() || null,
      unit_price: String(form.get("unit_price") ?? "0"),
      cost_price: String(form.get("cost_price") ?? "").trim() || null,
      supplier_name: String(form.get("supplier_name") ?? "").trim() || null,
      reorder_level: Number(form.get("reorder_level")),
      ...(!product ? { initial_stock: Number(form.get("initial_stock")) } : {}),
    };
    setBusy(true);
    setError("");
    try {
      await onSave(input);
      onClose();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DialogFrame title={product ? "Edit product" : "Add a product"}
      eyebrow="Product catalog" onClose={onClose}>
      <form onSubmit={submit} className="grid gap-x-4 gap-y-4 px-6 py-6 sm:grid-cols-2 sm:px-7">
        <label className="form-label sm:col-span-2">
          Product name
          <input autoFocus name="name" required maxLength={160}
            defaultValue={product?.name} className="form-control" placeholder="e.g. Wireless keyboard" />
        </label>
        <label className="form-label">
          SKU
          <input name="sku" required maxLength={64} defaultValue={product?.sku}
            className="form-control" placeholder="e.g. KEY-1042" />
        </label>
        <label className="form-label">
          Category
          <input name="category" maxLength={100} defaultValue={product?.category ?? ""}
            className="form-control" placeholder="Accessories" />
        </label>
        <label className="form-label">
          Unit price
          <input name="unit_price" type="number" required min="0" step="0.01"
            defaultValue={product?.unit_price ?? "0.00"} className="form-control" />
        </label>
        <label className="form-label">
          Cost price · optional
          <input name="cost_price" type="number" min="0" step="0.01"
            defaultValue={product?.cost_price ?? ""} className="form-control" />
        </label>
        <label className="form-label">
          Reorder point
          <input name="reorder_level" type="number" required min="0" step="1"
            defaultValue={product?.reorder_level ?? 0} className="form-control" />
        </label>
        {!product && (
          <label className="form-label">
            Opening stock
            <input name="initial_stock" type="number" required min="0" step="1"
              defaultValue="0" className="form-control" />
          </label>
        )}
        <label className="form-label">
          Supplier · optional
          <input name="supplier_name" maxLength={160}
            defaultValue={product?.supplier_name ?? ""} className="form-control" />
        </label>
        <label className="form-label sm:col-span-2">
          Description
          <textarea name="description" rows={3} maxLength={5000}
            defaultValue={product?.description ?? ""} className="form-control resize-y" />
        </label>
        {error && <p role="alert" className="alert-error sm:col-span-2">{error}</p>}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 sm:col-span-2">
          <button type="button" onClick={onClose} className="button-secondary">Cancel</button>
          <button disabled={busy} className="button-primary">
            {busy ? "Saving..." : product ? "Save changes" : "Create product"}
          </button>
        </div>
      </form>
    </DialogFrame>
  );
}

function StockDialog({
  product, onClose, onSave,
}: {
  product: Product; onClose: () => void;
  onSave: (delta: number, reason: string) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = Number(form.get("amount"));
    setBusy(true);
    setError("");
    try {
      await onSave(form.get("direction") === "remove" ? -amount : amount,
        String(form.get("reason") ?? "").trim());
      onClose();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DialogFrame title={product.name} eyebrow="Stock adjustment" onClose={onClose} width="max-w-md">
      <form onSubmit={submit} className="space-y-5 px-6 py-6 sm:px-7">
        <div className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-3">
          <span className="text-sm text-slate-500">Current on hand</span>
          <span className="text-lg font-semibold text-slate-900">
            {product.quantity_on_hand.toLocaleString()} <span className="text-xs font-medium text-slate-400">units</span>
          </span>
        </div>
        <label className="form-label">
          Action
          <select autoFocus name="direction" className="form-control">
            <option value="add">Receive stock</option>
            <option value="remove">Remove stock</option>
          </select>
        </label>
        <label className="form-label">
          Quantity
          <input name="amount" type="number" min="1" step="1" required
            className="form-control" placeholder="Enter whole units" />
        </label>
        <label className="form-label">
          Reason
          <input name="reason" required maxLength={250} className="form-control"
            placeholder="Purchase order, damaged goods, count..." />
        </label>
        {error && <p role="alert" className="alert-error">{error}</p>}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
          <button type="button" onClick={onClose} className="button-secondary">Cancel</button>
          <button disabled={busy} className="button-primary">{busy ? "Saving..." : "Record adjustment"}</button>
        </div>
      </form>
    </DialogFrame>
  );
}

function HistoryDialog({ product, onClose }: { product: Product; onClose: () => void }) {
  const [items, setItems] = useState<StockHistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let mounted = true;
    void listStockMovements(product.id)
      .then(data => {
        if (mounted) {
          setItems(data);
          setHasMore(data.length === 50);
        }
      })
      .catch(failure => { if (mounted) setError(errorMessage(failure)); })
      .finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, [product.id]);

  async function loadMore() {
    setLoadingMore(true);
    try {
      const next = await listStockMovements(product.id, items.length);
      setItems(current => [...current, ...next]);
      setHasMore(next.length === 50);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setLoadingMore(false);
    }
  }

  return (
    <DialogFrame title="Stock movement history" eyebrow={`${product.sku} · ${product.name}`}
      onClose={onClose} width="max-w-2xl">
      <div className="max-h-[65vh] overflow-y-auto px-6 py-5 sm:px-7">
        {loading && <div className="space-y-3">{[0, 1, 2].map(item =>
          <div key={item} className="h-16 animate-pulse rounded-xl bg-slate-100" />)}</div>}
        {error && <p role="alert" className="alert-error">{error}</p>}
        {!loading && !error && items.length === 0 && (
          <div className="empty-state">
            <Activity size={25} />
            <p className="mt-3 font-semibold text-slate-800">No movements yet</p>
            <p className="mt-1 text-sm text-slate-500">Receipts and adjustments appear here when recorded.</p>
          </div>
        )}
        {!loading && items.length > 0 && (
          <>
            <ol className="divide-y divide-slate-100">
              {items.map(item => (
                <li key={item.id} className="flex flex-wrap items-center gap-3 py-4 first:pt-0 last:pb-0">
                  <span className={`movement-icon ${item.delta > 0 ? "movement-in" : "movement-out"}`}>
                    {item.delta > 0 ? <ArrowUpRight size={16} /> : <ArrowDownRight size={16} />}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-semibold text-slate-800">{item.reason}</p>
                    <p className="mt-1 text-xs text-slate-500">
                      {item.user_email ?? "Unknown user"} · {new Date(item.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className={`text-sm font-semibold ${item.delta > 0 ? "text-emerald-700" : "text-rose-700"}`}>
                      {item.delta > 0 ? "+" : ""}{item.delta} units
                    </p>
                    <p className="mt-1 text-xs text-slate-500">Balance {item.quantity_after}</p>
                  </div>
                </li>
              ))}
            </ol>
            {hasMore && (
              <div className="pt-5 text-center">
                <button onClick={() => void loadMore()} disabled={loadingMore} className="button-secondary">
                  {loadingMore ? "Loading movements..." : "Load older movements"}
                </button>
              </div>
            )}
          </>
        )}
      </div>
    </DialogFrame>
  );
}
function SupplierDialog({
  supplier, onClose, onSave,
}: {
  supplier: Supplier | null;
  onClose: () => void;
  onSave: (input: SupplierInput, supplierId?: number) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const input: SupplierInput = {
      name: String(form.get("name") ?? "").trim(),
      contact_person: String(form.get("contact_person") ?? "").trim() || null,
      email: String(form.get("email") ?? "").trim() || null,
      phone: String(form.get("phone") ?? "").trim() || null,
      address: String(form.get("address") ?? "").trim() || null,
      notes: String(form.get("notes") ?? "").trim() || null,
    };

    setBusy(true);
    setError("");
    try {
      await onSave(input, supplier?.id);
      onClose();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DialogFrame title={supplier ? "Edit supplier" : "Add supplier"}
      eyebrow="Supplier management" onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4 px-6 py-6 sm:grid-cols-2 sm:px-7">
        <label className="form-label sm:col-span-2">
          Supplier name *
          <input autoFocus name="name" required maxLength={160}
            defaultValue={supplier?.name ?? ""} className="form-control"
            placeholder="Company or supplier name" />
        </label>
        <label className="form-label">
          Contact person
          <input name="contact_person" maxLength={160}
            defaultValue={supplier?.contact_person ?? ""} className="form-control"
            placeholder="Contact name" />
        </label>
        <label className="form-label">
          Email
          <input name="email" type="email" maxLength={254}
            defaultValue={supplier?.email ?? ""} className="form-control"
            placeholder="supplier@company.com" />
        </label>
        <label className="form-label">
          Phone
          <input name="phone" maxLength={40}
            defaultValue={supplier?.phone ?? ""} className="form-control"
            placeholder="+1 555 000 0000" />
        </label>
        <label className="form-label">
          Address
          <input name="address" maxLength={500}
            defaultValue={supplier?.address ?? ""} className="form-control"
            placeholder="Supplier address" />
        </label>
        <label className="form-label sm:col-span-2">
          Notes
          <textarea name="notes" rows={3} maxLength={3000}
            defaultValue={supplier?.notes ?? ""} className="form-control resize-y"
            placeholder="Additional supplier details..." />
        </label>
        {error && <p role="alert" className="alert-error sm:col-span-2">{error}</p>}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 sm:col-span-2">
          <button type="button" onClick={onClose} className="button-secondary">Cancel</button>
          <button disabled={busy} className="button-primary">
            {busy ? "Saving..." : supplier ? "Save supplier" : "Create supplier"}
          </button>
        </div>
      </form>
    </DialogFrame>
  );
}

function PurchaseOrderDialog({
  suppliers, products, onClose, onSave,
}: {
  suppliers: Supplier[];
  products: Product[];
  onClose: () => void;
  onSave: (input: PurchaseOrderInput) => Promise<void>;
}) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const productId = Number(form.get("product_id"));
    const quantity = Number(form.get("ordered_quantity"));
    const cost = String(form.get("unit_cost") ?? "").trim();

    if (!Number.isInteger(productId) || productId <= 0) {
      setError("Please select a product.");
      return;
    }
    if (!Number.isInteger(quantity) || quantity <= 0) {
      setError("Ordered quantity must be a positive whole number.");
      return;
    }
    if (!cost || !Number.isFinite(Number(cost)) || Number(cost) < 0) {
      setError("Please enter a valid unit cost.");
      return;
    }

    const input: PurchaseOrderInput = {
      supplier_id: Number(form.get("supplier_id")),
      order_number: String(form.get("order_number") ?? "").trim(),
      order_date: String(form.get("order_date") ?? ""),
      expected_date: String(form.get("expected_date") ?? "").trim() || null,
      notes: String(form.get("notes") ?? "").trim() || null,
      items: [{
        product_id: productId,
        ordered_quantity: quantity,
        unit_cost: cost,
      }],
    };

    setBusy(true);
    setError("");
    try {
      await onSave(input);
      onClose();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <DialogFrame title="Create purchase order" eyebrow="Procurement"
      onClose={onClose} width="max-w-2xl">
      <form onSubmit={submit} className="grid gap-4 px-6 py-6 sm:grid-cols-2 sm:px-7">
        <label className="form-label">
          Supplier *
          <select autoFocus name="supplier_id" required defaultValue="" className="form-control">
            <option value="" disabled>Select supplier</option>
            {suppliers.filter(item => item.is_active).map(item => (
              <option key={item.id} value={item.id}>{item.name}</option>
            ))}
          </select>
        </label>
        <label className="form-label">
          Order number *
          <input name="order_number" required maxLength={80}
            className="form-control" placeholder="PO-2026-001" />
        </label>
        <label className="form-label">
          Order date *
          <input name="order_date" type="date" required
            defaultValue={new Date().toISOString().slice(0, 10)}
            className="form-control" />
        </label>
        <label className="form-label">
          Expected delivery
          <input name="expected_date" type="date" className="form-control" />
        </label>

        <div className="sm:col-span-2">
          <p className="mb-3 text-sm font-semibold text-slate-800">Order item</p>
          <div className="grid gap-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4 sm:grid-cols-2">
            <label className="form-label sm:col-span-2">
              Product *
              <select name="product_id" required defaultValue="" className="form-control">
                <option value="" disabled>Select product</option>
                {products.map(item => (
                  <option key={item.id} value={item.id}>{item.name} ({item.sku})</option>
                ))}
              </select>
            </label>
            <label className="form-label">
              Ordered quantity *
              <input name="ordered_quantity" type="number" required min="1" step="1"
                defaultValue="1" className="form-control" />
            </label>
            <label className="form-label">
              Unit cost *
              <input name="unit_cost" type="number" required min="0" step="0.01"
                className="form-control" placeholder="0.00" />
            </label>
          </div>
          <p className="form-help mt-2">
            This form creates one product line per purchase order.
          </p>
        </div>

        <label className="form-label sm:col-span-2">
          Notes
          <textarea name="notes" rows={3} maxLength={3000}
            className="form-control resize-y" placeholder="Optional order notes..." />
        </label>
        {error && <p role="alert" className="alert-error sm:col-span-2">{error}</p>}
        <div className="flex justify-end gap-2 border-t border-slate-100 pt-4 sm:col-span-2">
          <button type="button" onClick={onClose} className="button-secondary">Cancel</button>
          <button disabled={busy || suppliers.every(item => !item.is_active) || products.length === 0}
            className="button-primary">
            {busy ? "Creating..." : "Create purchase order"}
          </button>
        </div>
      </form>
    </DialogFrame>
  );
}

function ProductActionMenu({
  product, isAdmin, onAdjust, onHistory, onEdit, onArchive,
}: {
  product: Product; isAdmin: boolean;
  onAdjust: () => void; onHistory: () => void;
  onEdit: () => void; onArchive: () => void;
}) {
  const menu = useRef<HTMLDetailsElement>(null);

  function run(action: () => void) {
    menu.current?.removeAttribute("open");
    action();
  }

  return (
    <details ref={menu} className="product-action-menu"
      onBlur={event => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
          menu.current?.removeAttribute("open");
        }
      }}
      onKeyDown={event => {
        if (event.key === "Escape") {
          menu.current?.removeAttribute("open");
          menu.current?.querySelector("summary")?.focus();
        }
      }}>
      <summary aria-label={`Actions for ${product.name}`} title="Product actions">
        <MoreHorizontal size={17} />
      </summary>
      <div className="product-action-popover">
        <button onClick={() => run(onAdjust)}><Boxes size={14} /> Adjust stock</button>
        <button onClick={() => run(onHistory)}><Activity size={14} /> Movement history</button>
        {isAdmin && (
          <>
            <span className="product-action-divider" />
            <button onClick={() => run(onEdit)}><Settings size={14} /> Edit product</button>
            <button className="product-action-danger" onClick={() => run(onArchive)}>
              <AlertCircle size={14} /> Archive product
            </button>
          </>
        )}
      </div>
    </details>
  );
}

const navItems = [
  { label: "Overview", id: "overview", icon: LayoutDashboard },
  { label: "Products", id: "products", icon: Package },
  { label: "Inventory", id: "inventory", icon: Boxes },
  { label: "Stock movements", id: "movements", icon: Activity },
  { label: "Suppliers", id: "suppliers", icon: Truck },
  { label: "Purchase Orders", id: "purchase-orders", icon: CalendarDays },
  { label: "Analytics", id: "analytics", icon: BarChart3 },
  { label: "AI Forecasting", id: "forecasting", icon: BrainCircuit },
  { label: "Reports", id: "reports", icon: Download },
];

function Sidebar({
  collapsed, mobileOpen, active, onNavigate, onToggle, onReport, user, onSignOut,
}: {
  collapsed: boolean; mobileOpen: boolean; active: string;
  onNavigate: (id: string) => void; onToggle: () => void;
  onReport: () => void; user: User; onSignOut: () => void;
}) {
  return (
    <>
      <button aria-label="Close navigation" onClick={onToggle}
        className={`fixed inset-0 z-30 bg-slate-950/50 md:hidden ${mobileOpen ? "block" : "hidden"}`} />
      <aside className={`app-sidebar ${collapsed ? "sidebar-collapsed" : ""} ${mobileOpen ? "mobile-sidebar-open" : ""}`}>
        <div className="flex h-[76px] items-center justify-between border-b border-white/[.07] px-5">
          <Brand compact={collapsed} />
          <button className="sidebar-collapse hidden md:grid"
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
            title={collapsed ? "Expand navigation" : "Collapse navigation"}
            onClick={onToggle}>
            <ChevronLeft size={16} className={collapsed ? "rotate-180" : ""} />
          </button>
          <button className="grid h-9 w-9 place-items-center text-slate-400 md:hidden"
            aria-label="Close menu" onClick={onToggle}><X size={19} /></button>
        </div>

        <div className="px-3 pt-7">
          <p className={`sidebar-section ${collapsed ? "md:hidden" : ""}`}>Workspace</p>
          <nav className="mt-2 space-y-1">
            {navItems.map(item => (
              <a key={item.label} href="#"
                onClick={event => {
                  event.preventDefault();
                  if (item.id === "reports") {
                    onReport();
                    onNavigate("overview");
                  } else {
                    onNavigate(item.id);
                  }
                  if (mobileOpen) onToggle();
                }}
                aria-current={active === item.id ? "page" : undefined}
                title={collapsed ? item.label : undefined}
                className={`sidebar-link ${active === item.id ? "sidebar-link-active" : ""}`}>
                <item.icon size={18} strokeWidth={1.8} />
                <span className={collapsed ? "md:hidden" : ""}>{item.label}</span>
                {item.label === "Inventory" && (
                  <span className={`ml-auto sidebar-badge ${collapsed ? "md:hidden" : ""}`}>LIVE</span>
                )}
              </a>
            ))}
          </nav>
        </div>

        <div className="mt-8 px-3">
          <p className={`sidebar-section ${collapsed ? "md:hidden" : ""}`}>Coming later</p>
          <div className="mt-2 space-y-1">
            <div aria-disabled="true" title="Settings is not available yet"
              className="sidebar-link cursor-not-allowed opacity-40">
              <Settings size={18} strokeWidth={1.8} />
              <span className={collapsed ? "md:hidden" : ""}>Settings</span>
              <span className={`ml-auto text-[9px] ${collapsed ? "md:hidden" : ""}`}>SOON</span>
            </div>
          </div>
        </div>

        <div className={`mt-auto p-4 ${collapsed ? "md:px-3" : ""}`}>
          <div className={`workspace-card ${collapsed ? "md:justify-center md:p-2" : ""}`}>
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-blue-400/10 text-blue-300">
              <Sparkles size={15} />
            </span>
            <div className={collapsed ? "md:hidden" : ""}>
              <p className="text-xs font-semibold text-slate-200">Live workspace</p>
              <p className="mt-1 text-[10px] leading-4 text-slate-500">Connected to your inventory data.</p>
            </div>
          </div>
        </div>

        <div className="sidebar-user">
          <span className="avatar">{user.email.slice(0, 1).toUpperCase()}</span>
          <div className={`min-w-0 flex-1 ${collapsed ? "md:hidden" : ""}`}>
            <p className="truncate text-xs font-medium text-slate-200">{user.email}</p>
            <p className="mt-0.5 text-[10px] text-slate-500">
              {user.role === "ADMIN" ? "Administrator" : "Staff"}
            </p>
          </div>
          <button onClick={onSignOut} title="Sign out" aria-label="Sign out"
            className="text-slate-500 hover:text-white"><LogOut size={16} /></button>
        </div>
      </aside>
    </>
  );
}

function MetricCard({
  label, value, detail, icon: Icon, color, onClick, valueTitle,
}: {
  label: string; value: string; detail: string;
  icon: typeof Package; color: string; onClick?: () => void; valueTitle?: string;
}) {
  const content = (
    <>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-[13px] font-medium text-slate-500">{label}</p>
          <p title={valueTitle ?? value}
            className="mt-3 truncate text-[25px] font-semibold tracking-[-.045em] text-slate-950 sm:text-[28px]">
            {value}
          </p>
        </div>
        <span className={`metric-icon ${color}`}><Icon size={18} strokeWidth={1.9} /></span>
      </div>
      <p className="mt-3 truncate text-xs text-slate-400">{detail}</p>
    </>
  );
  return onClick
    ? <button type="button" onClick={onClick} className="metric-card metric-card-button text-left">{content}</button>
    : <article className="metric-card">{content}</article>;
}

function SectionHeading({
  eyebrow, title, detail, action,
}: {
  eyebrow: string; title: string; detail: string; action?: React.ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-950">{title}</h2>
        <p className="mt-1 text-sm text-slate-500">{detail}</p>
      </div>
      {action}
    </div>
  );
}
export default function Dashboard() {
  const [user, setUser] = useState<User | null>(null);
  const [products, setProducts] = useState<Product[]>([]);
  const [summary, setSummary] = useState<InventorySummary | null>(null);
  const [suppliers, setSuppliers] = useState<Supplier[]>([]);
  const [purchaseOrders, setPurchaseOrders] = useState<PurchaseOrder[]>([]);
  const [loading, setLoading] = useState(true);
  const [pageError, setPageError] = useState("");
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [currentDate, setCurrentDate] = useState("");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [active, setActive] = useState("overview");
  const [profileOpen, setProfileOpen] = useState(false);

  const [productDialog, setProductDialog] = useState<Product | null | "new">(null);
  const [stockProduct, setStockProduct] = useState<Product | null>(null);
  const [historyProduct, setHistoryProduct] = useState<Product | null>(null);
  const [supplierDialog, setSupplierDialog] = useState<Supplier | null | "new">(null);
  const [orderDialog, setOrderDialog] = useState(false);

  const searchRef = useRef<HTMLInputElement>(null);
  const profileRef = useRef<HTMLDivElement>(null);

  const [categoryFilter, setCategoryFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [sortBy, setSortBy] = useState("name");
  const [page, setPage] = useState(1);
  const pageSize = 8;

  const refresh = useCallback(async () => {
    const [catalog, inventory, supplierList, orderList] = await Promise.all([
      listProducts(),
      getInventorySummary(),
      listSuppliers(),
      listPurchaseOrders(),
    ]);
    setProducts(catalog);
    setSummary(inventory);
    setSuppliers(supplierList);
    setPurchaseOrders(orderList);
  }, []);

  useEffect(() => {
    let mounted = true;
    const dateFrame = window.requestAnimationFrame(() => {
      setCurrentDate(new Intl.DateTimeFormat(undefined, {
        weekday: "long", month: "long", day: "numeric", year: "numeric",
      }).format(new Date()));
    });

    async function restore() {
      try {
        const current = await getCurrentUser();
        const [catalog, inventory, supplierList, orderList] = await Promise.all([
          listProducts(),
          getInventorySummary(),
          listSuppliers(),
          listPurchaseOrders(),
        ]);
        if (mounted) {
          setUser(current);
          setProducts(catalog);
          setSummary(inventory);
          setSuppliers(supplierList);
          setPurchaseOrders(orderList);
        }
      } catch (failure) {
        if (mounted && failure instanceof Error &&
          failure.message !== "Invalid or missing access token") {
          setPageError(failure.message);
        }
      } finally {
        if (mounted) setLoading(false);
      }
    }

    void restore();
    return () => {
      mounted = false;
      window.cancelAnimationFrame(dateFrame);
    };
  }, []);

  useEffect(() => {
    function handleSearchShortcut(event: KeyboardEvent) {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        searchRef.current?.focus();
      }
    }
    window.addEventListener("keydown", handleSearchShortcut);
    return () => window.removeEventListener("keydown", handleSearchShortcut);
  }, []);

  useEffect(() => {
    if (!profileOpen) return;
    function handleOutsidePointer(event: PointerEvent) {
      if (event.target instanceof Node && !profileRef.current?.contains(event.target)) {
        setProfileOpen(false);
      }
    }
    function handleProfileEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setProfileOpen(false);
    }
    document.addEventListener("pointerdown", handleOutsidePointer);
    document.addEventListener("keydown", handleProfileEscape);
    return () => {
      document.removeEventListener("pointerdown", handleOutsidePointer);
      document.removeEventListener("keydown", handleProfileEscape);
    };
  }, [profileOpen]);

  async function afterMutation(message: string) {
    setNotice(message);
    setPageError("");
    try {
      await refresh();
    } catch (failure) {
      setPageError(`Saved successfully, but refresh failed: ${errorMessage(failure)}`);
    }
  }

  function authenticated(result: SessionResponse) {
    setUser(result.user);
    setLoading(true);
    setPageError("");
    void refresh()
      .catch(failure => setPageError(errorMessage(failure)))
      .finally(() => setLoading(false));
  }

  function signOut() {
    void signOutRequest()
      .catch(failure => setPageError(errorMessage(failure)))
      .finally(() => {
        setUser(null);
        setProducts([]);
        setSummary(null);
        setSuppliers([]);
        setPurchaseOrders([]);
        setHistoryProduct(null);
        setProfileOpen(false);
      });
  }

  async function saveProduct(input: ProductInput) {
    const creating = productDialog === "new";
    if (creating) await createProduct(input);
    else if (productDialog) await updateProduct(productDialog.id, input);
    await afterMutation(creating ? "Product added to the catalog." : "Product details saved.");
  }

  async function saveStock(delta: number, reason: string) {
    if (!stockProduct) return;
    await adjustStock(stockProduct.id, delta, reason);
    await afterMutation("Stock adjustment recorded.");
  }

  async function archiveProduct(product: Product) {
    if (!window.confirm(`Archive ${product.name}? It will leave the active catalog, and its movement history will remain.`)) return;
    try {
      await deleteProduct(product.id);
      await afterMutation("Product archived successfully.");
    } catch (failure) {
      setPageError(errorMessage(failure));
    }
  }

  async function saveSupplier(input: SupplierInput, supplierId?: number) {
    if (supplierId) await updateSupplier(supplierId, input);
    else await createSupplier(input);
    await afterMutation(supplierId ? "Supplier updated successfully." : "Supplier created successfully.");
  }

  async function archiveSupplier(supplier: Supplier) {
    if (!window.confirm(`Deactivate ${supplier.name}?`)) return;
    try {
      await deactivateSupplier(supplier.id);
      await afterMutation("Supplier deactivated successfully.");
    } catch (failure) {
      setPageError(errorMessage(failure));
    }
  }

  async function savePurchaseOrder(input: PurchaseOrderInput) {
    await createPurchaseOrder(input);
    await afterMutation("Purchase order created successfully.");
  }

  async function changePurchaseOrderStatus(
    orderId: number,
    status: "ORDERED" | "CANCELLED",
  ) {
    try {
      await updatePurchaseOrderStatus(orderId, status);
      await afterMutation(status === "ORDERED" ? "Purchase order confirmed." : "Purchase order cancelled.");
    } catch (failure) {
      setPageError(errorMessage(failure));
    }
  }

  async function receiveOrderItem(orderId: number, itemId: number, quantity: number) {
    const amount = window.prompt("Enter quantity received:", String(quantity));
    if (amount === null) return;
    const received = Number(amount);
    if (!Number.isInteger(received) || received <= 0 || received > quantity) {
      setPageError(`Enter a whole number between 1 and ${quantity}.`);
      return;
    }
    try {
      await receivePurchaseOrderItem(orderId, itemId, received);
      await afterMutation("Stock received successfully.");
    } catch (failure) {
      setPageError(errorMessage(failure));
    }
  }

  const categories = useMemo(
    () => Array.from(new Set(
      products.map(product => product.category)
        .filter((category): category is string => Boolean(category)),
    )).sort((a, b) => a.localeCompare(b)),
    [products],
  );

  const matched = useMemo(() => {
    const term = query.trim().toLowerCase();
    const filtered = products.filter(product => {
      const searchMatch =
        `${product.name} ${product.sku} ${product.category ?? ""} ${product.supplier_name ?? ""}`
          .toLowerCase().includes(term);
      const state = product.quantity_on_hand === 0
        ? "out"
        : product.quantity_on_hand <= product.reorder_level ? "low" : "healthy";
      const statusMatch =
        statusFilter === "all" ||
        statusFilter === state ||
        (statusFilter === "attention" && state !== "healthy");
      return searchMatch &&
        (categoryFilter === "all" || product.category === categoryFilter) &&
        statusMatch;
    });

    return filtered.sort((a, b) =>
      sortBy === "value"
        ? Number(b.unit_price) * b.quantity_on_hand - Number(a.unit_price) * a.quantity_on_hand
        : sortBy === "quantity-asc"
          ? a.quantity_on_hand - b.quantity_on_hand
          : sortBy === "quantity-desc"
            ? b.quantity_on_hand - a.quantity_on_hand
            : a.name.localeCompare(b.name) || a.id - b.id,
    );
  }, [products, query, categoryFilter, statusFilter, sortBy]);

  const pageCount = Math.max(1, Math.ceil(matched.length / pageSize));
  const currentPage = Math.min(page, pageCount);
  const visible = matched.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  if (loading) {
    return (
      <main className="loading-screen">
        <div className="w-full max-w-6xl animate-pulse">
          <div className="h-7 w-40 rounded bg-slate-200" />
          <div className="mt-8 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {[0, 1, 2, 3, 4].map(i => (
              <div key={i} className="h-36 rounded-2xl bg-white" />
            ))}
          </div>
          <div className="mt-5 grid gap-5 lg:grid-cols-2">
            <div className="h-72 rounded-2xl bg-white" />
            <div className="h-72 rounded-2xl bg-white" />
          </div>
        </div>
      </main>
    );
  }

  if (!user) return <SignIn onAuthenticated={authenticated} />;

  if (!summary) {
    return (
      <main className="grid min-h-screen place-items-center bg-slate-50 px-4">
        <div className="max-w-md rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <AlertCircle className="mx-auto text-amber-600" size={28} />
          <h1 className="mt-4 text-lg font-semibold text-slate-900">Inventory data is unavailable</h1>
          <p className="mt-2 text-sm text-slate-500">
            {pageError || "Check the API and database connection, then retry."}
          </p>
          <button onClick={() => {
            setLoading(true);
            void refresh().catch(failure => setPageError(errorMessage(failure)))
              .finally(() => setLoading(false));
          }} className="button-primary mt-5">Retry connection</button>
        </div>
      </main>
    );
  }

  const total = summary.total_products;
  const stockStatus = [
    { label: "Healthy", count: summary.healthy_products, color: "bg-emerald-500", text: "text-emerald-700" },
    { label: "Low stock", count: summary.low_stock_products, color: "bg-amber-400", text: "text-amber-700" },
    { label: "Out of stock", count: summary.out_of_stock_products, color: "bg-rose-500", text: "text-rose-700" },
  ];
  const topProducts = summary.top_products;

  function exportCsv() {
    const csv = [
      "SKU,Name,Category,Supplier,Quantity,Reorder point,Unit price,Cost price",
      ...matched.map(product => [
        product.sku, product.name, product.category ?? "", product.supplier_name ?? "",
        product.quantity_on_hand, product.reorder_level, product.unit_price, product.cost_price ?? "",
      ].map(escapeCsvCell).join(",")),
    ].join("\r\n");

    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "stockwise-inventory.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  const isAdmin = user.role === "ADMIN";

  return (
    <div className="app-frame">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        active={active}
        onNavigate={id => { setActive(id); setPageError(""); setNotice(""); }}
        onReport={exportCsv}
        onToggle={() => {
          if (window.matchMedia("(min-width: 768px)").matches) {
            setCollapsed(value => !value);
          } else {
            setMobileOpen(value => !value);
          }
        }}
        user={user}
        onSignOut={signOut}
      />

      <div className="app-main">
        <header className="topbar">
          <div className="flex min-w-0 items-center gap-3">
            <button className="icon-button md:hidden" aria-label="Open navigation"
              onClick={() => setMobileOpen(true)}>
              <Menu size={19} />
            </button>
            <div className="hidden items-center gap-2 text-xs text-slate-400 lg:flex">
              <span>Workspace</span>
              <ChevronRight size={13} />
              <span className="font-semibold text-slate-700">
                {navItems.find(item => item.id === active)?.label ?? "Overview"}
              </span>
            </div>
            <span className="text-sm font-semibold text-slate-800 sm:inline lg:hidden">Stockwise</span>
          </div>

          <div className="topbar-actions">
            <label className="global-search">
              <Search size={16} className="shrink-0 text-slate-400" />
              <input ref={searchRef} value={query}
                onChange={event => { setQuery(event.target.value); setPage(1); }}
                placeholder="Search products..." aria-label="Search products" />
              <kbd>Ctrl K</kbd>
            </label>

            <button className="notification-button"
              aria-label={`${summary.low_stock_products + summary.out_of_stock_products} inventory alerts`}
              title="View reorder recommendations"
              onClick={() => setActive("inventory")}>
              <Bell size={18} />
              {summary.low_stock_products + summary.out_of_stock_products > 0 &&
                <span className="notification-dot" />}
            </button>

            <div ref={profileRef} className="relative">
              <button className="profile-button" onClick={() => setProfileOpen(value => !value)}
                aria-haspopup="true" aria-expanded={profileOpen}>
                <span className="avatar avatar-light">{user.email.slice(0, 1).toUpperCase()}</span>
                <span className="hidden text-left sm:block">
                  <span className="block max-w-32 truncate text-xs font-semibold text-slate-800">{user.email}</span>
                  <span className="mt-0.5 block text-[10px] text-slate-500">{user.role}</span>
                </span>
                <ChevronDown size={14} className="hidden text-slate-400 sm:block" />
              </button>
              {profileOpen && (
                <div className="profile-menu">
                  <p className="truncate border-b border-slate-100 px-3 py-2 text-xs text-slate-500">{user.email}</p>
                  <button onClick={signOut}><LogOut size={14} /> Sign out</button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="page-content" data-active={active}>
          {pageError && (
            <div role="alert" className="alert-banner alert-error mb-5">
              <AlertCircle size={16} />
              <span className="flex-1">{pageError}</span>
              <button onClick={() => setPageError("")} aria-label="Dismiss error"><X size={15} /></button>
            </div>
          )}
          {notice && (
            <div role="status" className="alert-banner alert-success mb-5">
              <Check size={16} />
              <span className="flex-1">{notice}</span>
              <button onClick={() => setNotice("")} aria-label="Dismiss message"><X size={15} /></button>
            </div>
          )}

          {active === "forecasting" ? (
            <ForecastingPage products={products} />

          ) : active === "products" ? (
            <>
              <section className="page-intro">
                <div>
                  <span className="eyebrow">PRODUCT CATALOG</span>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">Products</h1>
                  <p className="mt-1.5 text-sm text-slate-500">Manage your existing product catalog.</p>
                </div>
              </section>

              <section id="products" className="panel mt-5 !p-0">
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 px-5 py-5 sm:px-6">
                  <div>
                    <p className="eyebrow">Catalog</p>
                    <h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-950">Products</h2>
                    <p className="mt-1 text-xs text-slate-500">{matched.length.toLocaleString()} products in your current view</p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {isAdmin && <button onClick={() => setProductDialog("new")} className="button-primary"><Plus size={15} /> Add product</button>}
                    <button onClick={exportCsv} className="button-secondary"><Download size={15} /> Export CSV</button>
                  </div>
                </div>

                <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:px-6 lg:flex-row lg:items-center">
                  <label className="catalog-search">
                    <Search size={15} />
                    <input value={query} onChange={event => { setQuery(event.target.value); setPage(1); }}
                      aria-label="Filter catalog" placeholder="Search name, SKU, category or supplier" />
                  </label>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="hidden text-slate-400 lg:inline-flex"><SlidersHorizontal size={15} /></span>
                    <select aria-label="Filter by category" value={categoryFilter}
                      onChange={event => { setCategoryFilter(event.target.value); setPage(1); }}
                      className="filter-select">
                      <option value="all">All categories</option>
                      {categories.map(category => <option key={category} value={category}>{category}</option>)}
                    </select>
                    <select aria-label="Filter by stock status" value={statusFilter}
                      onChange={event => { setStatusFilter(event.target.value); setPage(1); }}
                      className="filter-select">
                      <option value="all">All stock</option>
                      <option value="attention">Needs attention</option>
                      <option value="healthy">Healthy</option>
                      <option value="low">Low stock</option>
                      <option value="out">Out of stock</option>
                    </select>
                    <select aria-label="Sort products" value={sortBy}
                      onChange={event => { setSortBy(event.target.value); setPage(1); }}
                      className="filter-select">
                      <option value="name">Name A-Z</option>
                      <option value="value">Highest value</option>
                      <option value="quantity-asc">Lowest quantity</option>
                      <option value="quantity-desc">Highest quantity</option>
                    </select>
                  </div>
                </div>

                <div className="overflow-x-auto">
                  <table className="catalog-table">
                    <thead>
                      <tr>
                        <th>Product</th><th>Category</th><th>On hand</th>
                        <th>Unit price</th><th>Cost price</th><th>Reorder point</th>
                        <th>Status</th><th className="text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visible.map(product => {
                        const out = product.quantity_on_hand === 0;
                        const low = !out && product.quantity_on_hand <= product.reorder_level;
                        return (
                          <tr key={product.id}>
                            <td>
                              <div className="flex min-w-[180px] items-center gap-3">
                                <span className="product-avatar">{product.name.slice(0, 2).toUpperCase()}</span>
                                <span className="min-w-0">
                                  <span className="block truncate text-[13px] font-semibold text-slate-800">{product.name}</span>
                                  <span className="mt-1 block text-[10px] font-medium tracking-wide text-slate-400">{product.sku}</span>
                                </span>
                              </div>
                            </td>
                            <td><span className="text-xs text-slate-600">{product.category || "—"}</span></td>
                            <td><span className="text-xs font-semibold text-slate-800">{product.quantity_on_hand.toLocaleString()}</span> <span className="text-[10px] text-slate-400">units</span></td>
                            <td><span className="text-xs font-medium text-slate-700">{currency.format(Number(product.unit_price))}</span></td>
                            <td><span className="text-xs text-slate-500">{product.cost_price == null ? "—" : currency.format(Number(product.cost_price))}</span></td>
                            <td><span className="text-xs text-slate-600">{product.reorder_level.toLocaleString()}</span></td>
                            <td><span className={`status-pill ${out ? "status-out" : low ? "status-low" : "status-healthy"}`}><i />{out ? "Out of stock" : low ? "Low stock" : "Healthy"}</span></td>
                            <td>
                              <div className="flex justify-end">
                                <ProductActionMenu product={product} isAdmin={isAdmin}
                                  onAdjust={() => setStockProduct(product)}
                                  onHistory={() => setHistoryProduct(product)}
                                  onEdit={() => setProductDialog(product)}
                                  onArchive={() => void archiveProduct(product)} />
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  {visible.length === 0 && (
                    <div className="empty-state px-5 py-12">
                      <Package size={27} />
                      <p className="mt-3 font-semibold text-slate-800">{products.length ? "No products match these filters" : "Your catalog is empty"}</p>
                      <p className="mt-1 text-sm text-slate-500">
                        {products.length ? "Try a different search or filter." : isAdmin ? "Add a product to start managing your inventory." : "Ask an administrator to add products."}
                      </p>
                      {!products.length && isAdmin && (
                        <button onClick={() => setProductDialog("new")} className="button-primary mt-4"><Plus size={15} /> Add first product</button>
                      )}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-4 text-xs text-slate-500 sm:px-6">
                  <span>Showing {matched.length ? ((currentPage - 1) * pageSize + 1).toLocaleString() : 0}–{Math.min(page * pageSize, matched.length).toLocaleString()} of {matched.length.toLocaleString()}</span>
                  <div className="flex items-center gap-2">
                    <button disabled={currentPage <= 1} onClick={() => setPage(currentPage - 1)} className="pagination-button"><ChevronLeft size={15} /> Previous</button>
                    <span className="px-1">{currentPage} / {pageCount}</span>
                    <button disabled={currentPage >= pageCount} onClick={() => setPage(currentPage + 1)} className="pagination-button">Next <ChevronRight size={15} /></button>
                  </div>
                </div>
              </section>
            </>

          ) : active === "suppliers" ? (
            <>
              <section className="page-intro">
                <div>
                  <span className="eyebrow">SUPPLIER DIRECTORY</span>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">Suppliers</h1>
                  <p className="mt-1.5 text-sm text-slate-500">Manage supplier contacts and purchasing relationships.</p>
                </div>
                {isAdmin && <button onClick={() => setSupplierDialog("new")} className="button-primary"><Plus size={15} /> Add supplier</button>}
              </section>

              <section className="panel mt-5 !p-0">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-5 sm:px-6">
                  <div>
                    <p className="eyebrow">Directory</p>
                    <h2 className="mt-1 text-lg font-semibold text-slate-950">Supplier records</h2>
                    <p className="mt-1 text-xs text-slate-500">
                      {suppliers.filter(item => item.is_active).length} active suppliers
                    </p>
                  </div>
                  {isAdmin && <button onClick={() => setSupplierDialog("new")} className="button-primary"><Plus size={15} /> New supplier</button>}
                </div>
                <div className="overflow-x-auto">
                  <table className="catalog-table">
                    <thead><tr><th>Supplier</th><th>Contact person</th><th>Email</th><th>Phone</th><th>Status</th><th className="text-right">Actions</th></tr></thead>
                    <tbody>
                      {suppliers.map(supplier => (
                        <tr key={supplier.id}>
                          <td>
                            <span className="block text-sm font-semibold text-slate-800">{supplier.name}</span>
                            <span className="mt-1 block text-[10px] text-slate-400">{supplier.address || "No address provided"}</span>
                          </td>
                          <td className="text-xs text-slate-600">{supplier.contact_person || "—"}</td>
                          <td className="text-xs text-slate-600">{supplier.email || "—"}</td>
                          <td className="text-xs text-slate-600">{supplier.phone || "—"}</td>
                          <td><span className={`status-pill ${supplier.is_active ? "status-healthy" : "status-out"}`}><i />{supplier.is_active ? "Active" : "Inactive"}</span></td>
                          <td>
                            {isAdmin && supplier.is_active ? (
                              <div className="flex justify-end gap-2">
                                <button className="button-secondary" onClick={() => setSupplierDialog(supplier)}>Edit</button>
                                <button className="button-secondary" onClick={() => void archiveSupplier(supplier)}>Deactivate</button>
                              </div>
                            ) : <span className="block text-right text-xs text-slate-400">{supplier.is_active ? "Read only" : "Inactive"}</span>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {suppliers.length === 0 && (
                    <div className="empty-state px-5 py-12">
                      <Truck size={27} />
                      <p className="mt-3 font-semibold text-slate-800">No suppliers yet</p>
                      <p className="mt-1 text-sm text-slate-500">Add a supplier to start managing purchasing relationships.</p>
                      {isAdmin && <button onClick={() => setSupplierDialog("new")} className="button-primary mt-4"><Plus size={15} /> Add supplier</button>}
                    </div>
                  )}
                </div>
              </section>
            </>

          ) : active === "purchase-orders" ? (
            <>
              <section className="page-intro">
                <div>
                  <span className="eyebrow">PROCUREMENT</span>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">Purchase Orders</h1>
                  <p className="mt-1.5 text-sm text-slate-500">Create orders, track deliveries and receive stock into inventory.</p>
                </div>
                {isAdmin && <button onClick={() => setOrderDialog(true)} className="button-primary"><Plus size={15} /> Create order</button>}
              </section>

              <section className="panel mt-5 !p-0">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-5 sm:px-6">
                  <div>
                    <p className="eyebrow">Procurement records</p>
                    <h2 className="mt-1 text-lg font-semibold text-slate-950">Purchase order history</h2>
                    <p className="mt-1 text-xs text-slate-500">{purchaseOrders.length} orders recorded</p>
                  </div>
                  {isAdmin && <button onClick={() => setOrderDialog(true)} className="button-primary"><Plus size={15} /> New purchase order</button>}
                </div>

                {purchaseOrders.length === 0 ? (
                  <div className="empty-state px-5 py-12">
                    <CalendarDays size={27} />
                    <p className="mt-3 font-semibold text-slate-800">No purchase orders yet</p>
                    <p className="mt-1 text-sm text-slate-500">Create an order to track supplier deliveries and incoming stock.</p>
                    {isAdmin && <button onClick={() => setOrderDialog(true)} className="button-primary mt-4"><Plus size={15} /> Create first order</button>}
                  </div>
                ) : (
                  <div className="divide-y divide-slate-100">
                    {purchaseOrders.map(order => {
                      const supplier = suppliers.find(item => item.id === order.supplier_id);
                      const canReceive = order.status === "ORDERED" || order.status === "PARTIALLY_RECEIVED";
                      return (
                        <article key={order.id} className="px-5 py-5 sm:px-6">
                          <div className="flex flex-wrap items-start justify-between gap-3">
                            <div>
                              <p className="text-sm font-semibold text-slate-900">{order.order_number}</p>
                              <p className="mt-1 text-xs text-slate-500">{supplier?.name ?? `Supplier #${order.supplier_id}`}</p>
                              <p className="mt-1 text-[11px] text-slate-400">
                                Ordered {order.order_date}{order.expected_date ? ` · Expected ${order.expected_date}` : ""}
                              </p>
                            </div>
                            <div className="text-right">
                              <span className={`status-pill ${order.status === "RECEIVED" ? "status-healthy" : order.status === "CANCELLED" ? "status-out" : "status-low"}`}>
                                <i />{order.status.replaceAll("_", " ")}
                              </span>
                              <p className="mt-2 text-sm font-semibold text-slate-900">{currency.format(Number(order.total_amount))}</p>
                            </div>
                          </div>

                          <div className="mt-4 overflow-x-auto">
                            <table className="w-full min-w-[500px] text-left text-xs">
                              <thead className="text-[10px] uppercase tracking-wide text-slate-400">
                                <tr><th className="pb-2">Product</th><th className="pb-2">Ordered</th><th className="pb-2">Received</th><th className="pb-2">Unit cost</th><th className="pb-2 text-right">Action</th></tr>
                              </thead>
                              <tbody>
                                {order.items.map(item => {
                                  const product = products.find(entry => entry.id === item.product_id);
                                  const remaining = item.ordered_quantity - item.received_quantity;
                                  return (
                                    <tr key={item.id} className="border-t border-slate-100">
                                      <td className="py-3 font-medium text-slate-700">{product?.name ?? `Product #${item.product_id}`}</td>
                                      <td className="py-3 text-slate-600">{item.ordered_quantity}</td>
                                      <td className="py-3 text-slate-600">{item.received_quantity}</td>
                                      <td className="py-3 text-slate-600">{currency.format(Number(item.unit_cost))}</td>
                                      <td className="py-3 text-right">
                                        {isAdmin && canReceive && remaining > 0 ? (
                                          <button className="button-secondary"
                                            onClick={() => void receiveOrderItem(order.id, item.id, remaining)}>
                                            Receive ({remaining})
                                          </button>
                                        ) : <span className="text-slate-400">{remaining === 0 ? "Complete" : "—"}</span>}
                                      </td>
                                    </tr>
                                  );
                                })}
                              </tbody>
                            </table>
                          </div>

                          {order.notes && <p className="mt-3 text-xs text-slate-500">Notes: {order.notes}</p>}
                          {isAdmin && (
                            <div className="mt-4 flex flex-wrap justify-end gap-2 border-t border-slate-100 pt-3">
                              {order.status === "DRAFT" && (
                                <button className="button-secondary" onClick={() => void changePurchaseOrderStatus(order.id, "ORDERED")}>
                                  Confirm order
                                </button>
                              )}
                              {(order.status === "DRAFT" || order.status === "ORDERED") && (
                                <button className="button-secondary" onClick={() => void changePurchaseOrderStatus(order.id, "CANCELLED")}>
                                  Cancel order
                                </button>
                              )}
                            </div>
                          )}
                        </article>
                      );
                    })}
                  </div>
                )}
              </section>
            </>

          ) : active === "inventory" ? (
            <>
              <section className="page-intro">
                <div>
                  <span className="eyebrow">STOCK CONTROL</span>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">Inventory</h1>
                  <p className="mt-1.5 text-sm text-slate-500">Monitor stock health and replenishment priorities.</p>
                </div>
              </section>

              <section className="mt-5">
                <article className="panel">
                  <SectionHeading eyebrow="Stock health" title="Inventory distribution"
                    detail={`${total.toLocaleString()} active products by current stock status`} />
                  {total === 0 ? (
                    <div className="empty-state">
                      <Boxes size={26} />
                      <p className="mt-3 font-semibold text-slate-800">Your inventory is ready to take shape</p>
                      <p className="mt-1 max-w-sm text-sm text-slate-500">Add products to see stock health and inventory distribution.</p>
                    </div>
                  ) : (
                    <>
                      <div className="inventory-health-bar mt-8" role="img"
                        aria-label={`Inventory health: ${summary.healthy_products} healthy, ${summary.low_stock_products} low stock, ${summary.out_of_stock_products} out of stock`}>
                        {stockStatus.map(item => (
                          <div key={item.label} title={`${item.label}: ${item.count} products`}
                            className={`${item.color} transition-all duration-500`}
                            style={{ width: `${(item.count / total) * 100}%` }} />
                        ))}
                      </div>
                      <div className="mt-6 grid gap-3 sm:grid-cols-3">
                        {stockStatus.map(item => (
                          <div key={item.label} className="health-stat">
                            <div className="flex items-center gap-2">
                              <i className={`h-2 w-2 rounded-full ${item.color}`} />
                              <span className="text-xs font-medium text-slate-500">{item.label}</span>
                            </div>
                            <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">{item.count.toLocaleString()}</p>
                            <p className={`mt-1 text-xs font-medium ${item.text}`}>{total ? Math.round(item.count / total * 100) : 0}% of catalog</p>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </article>
              </section>

              <section id="reorder" className="panel mt-5">
                <SectionHeading eyebrow="Inventory action" title="Reorder recommendations"
                  detail="Items at or below their saved reorder point"
                  action={<button onClick={() => { setStatusFilter("attention"); setActive("products"); }}
                    className="text-xs font-semibold text-blue-700 hover:text-blue-800">View catalog <ChevronRight size={14} className="inline" /></button>} />
                {summary.replenishment.length === 0 ? (
                  <div className="flex items-center gap-3 rounded-xl border border-emerald-100 bg-emerald-50/70 px-4 py-4">
                    <span className="grid h-9 w-9 place-items-center rounded-lg bg-white text-emerald-600"><Check size={17} /></span>
                    <div>
                      <p className="text-sm font-semibold text-emerald-900">Stock levels are on track</p>
                      <p className="mt-0.5 text-xs text-emerald-800/70">No active products currently need replenishment.</p>
                    </div>
                  </div>
                ) : (
                  <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
                    {summary.replenishment.slice(0, 3).map(product => (
                      <div key={product.id} className="reorder-card">
                        <div className="flex min-w-0 items-start gap-3">
                          <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-lg ${product.quantity_on_hand === 0 ? "bg-rose-50 text-rose-600" : "bg-amber-50 text-amber-700"}`}>
                            <AlertTriangle size={16} />
                          </span>
                          <div className="min-w-0 flex-1">
                            <p className="truncate text-sm font-semibold text-slate-800">{product.name}</p>
                            <p className="mt-1 truncate text-[10px] text-slate-400">{product.sku} · Reorder at {product.reorder_level}</p>
                          </div>
                          <span className={`text-xs font-semibold ${product.quantity_on_hand === 0 ? "text-rose-700" : "text-amber-700"}`}>{product.quantity_on_hand} left</span>
                        </div>
                        <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-3">
                          <span className="text-[10px] text-slate-400">{product.category || "Uncategorized"}</span>
                          <button onClick={() => setStockProduct(products.find(item => item.id === product.id) ?? product)}
                            className="text-xs font-semibold text-blue-700 hover:text-blue-900">Receive stock <ArrowDownRight size={13} className="ml-1 inline" /></button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
                {summary.replenishment.length > 3 && <p className="mt-3 text-right text-[11px] text-slate-400">+ {summary.replenishment.length - 3} more items need attention</p>}
              </section>
            </>

          ) : active === "analytics" ? (
            <>
              <section className="page-intro">
                <div>
                  <span className="eyebrow">BUSINESS INSIGHTS</span>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">Analytics</h1>
                  <p className="mt-1.5 text-sm text-slate-500">Explore inventory trends and product value.</p>
                </div>
              </section>
              <section className="mt-5 grid gap-5 xl:grid-cols-2">
                <article className="panel">
                  <SectionHeading eyebrow="Inventory trends" title="Inventory overview" detail="Daily stock value and units · last 30 days" />
                  <p className="mb-1 mt-1 text-[11px] text-slate-400">Value uses current unit prices; historical prices are not stored.</p>
                  <InventoryOverviewChart data={summary.inventory_trend_30d} />
                </article>
                <article className="panel">
                  <SectionHeading eyebrow="Value analysis" title="Top products" detail="Highest current inventory value · actual units on hand" />
                  <TopProductsChart products={topProducts} />
                </article>
              </section>
            </>

          ) : active === "movements" ? (
            <>
              <section className="page-intro">
                <div>
                  <span className="eyebrow">STOCK ACTIVITY</span>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">Stock movements</h1>
                  <p className="mt-1.5 text-sm text-slate-500">Review recent stock receipts and removals.</p>
                </div>
              </section>
              <section className="panel mt-5">
                <SectionHeading eyebrow="Activity" title="Recent stock movements"
                  detail={`Last 30 days · ${summary.stock_received_30d.toLocaleString()} received and ${summary.stock_removed_30d.toLocaleString()} removed`} />
                {summary.recent_movements.length === 0 ? (
                  <div className="empty-state">
                    <Activity size={26} />
                    <p className="mt-3 font-semibold text-slate-800">Activity will appear here</p>
                    <p className="mt-1 text-sm text-slate-500">Recorded stock adjustments show the product, reason, and user.</p>
                  </div>
                ) : (
                  <ol className="divide-y divide-slate-100">
                    {summary.recent_movements.map((movement: StockMovement) => (
                      <li key={movement.id} className="flex items-center gap-3 py-3">
                        <span className={`movement-icon ${movement.delta > 0 ? "movement-in" : "movement-out"}`}>
                          {movement.delta > 0 ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-xs font-semibold text-slate-800">{movement.product_name}</p>
                          <p className="mt-1 truncate text-[10px] text-slate-400">{movement.reason} · {movement.user_email ?? "Unknown user"}</p>
                        </div>
                        <div className="text-right">
                          <p className={`text-xs font-semibold ${movement.delta > 0 ? "text-emerald-700" : "text-rose-700"}`}>{movement.delta > 0 ? "+" : ""}{movement.delta}</p>
                          <p className="mt-1 text-[10px] text-slate-400">{new Date(movement.created_at).toLocaleDateString()}</p>
                        </div>
                      </li>
                    ))}
                  </ol>
                )}
              </section>
            </>

          ) : (
            <>
              <section id="overview" className="page-intro dashboard-welcome">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="eyebrow">INVENTORY OVERVIEW</span>
                    <span className="live-pill"><i />Live data</span>
                  </div>
                  <h1 className="mt-2 text-[28px] font-semibold tracking-[-.045em] text-slate-950 sm:text-[34px]">
                    Welcome back, {user.email.split("@")[0]}
                  </h1>
                  <p className="mt-1.5 text-sm text-slate-500">Your inventory performance and stock priorities, all in one place.</p>
                  <p className="mt-3 flex items-center gap-2 text-xs font-medium text-slate-400">
                    <CalendarDays size={14} className="text-blue-500" />{currentDate}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button className="button-secondary hidden sm:inline-flex" onClick={exportCsv}><Download size={15} /> Export report</button>
                  {isAdmin && <button className="button-primary" onClick={() => setProductDialog("new")}><Plus size={16} /> Add product</button>}
                </div>
              </section>

              <section className="dashboard-kpis grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
                <MetricCard label="Inventory value"
                  value={Math.abs(Number(summary.inventory_value)) >= 1_000_000
                    ? shortCurrency.format(Number(summary.inventory_value))
                    : currency.format(Number(summary.inventory_value))}
                  valueTitle={currency.format(Number(summary.inventory_value))}
                  detail="Current stock value" icon={BarChart3} color="icon-blue" />
                <MetricCard label="Active products" value={summary.total_products.toLocaleString()}
                  detail="Active catalog items" icon={Package} color="icon-violet"
                  onClick={() => setActive("products")} />
                <MetricCard label="Units in stock" value={summary.total_units.toLocaleString()}
                  detail="Total available units" icon={Boxes} color="icon-cyan"
                  onClick={() => setActive("inventory")} />
                <MetricCard label="Low stock" value={summary.low_stock_products.toLocaleString()}
                  detail="Need replenishment" icon={Bell} color="icon-amber"
                  onClick={() => { setStatusFilter("low"); setActive("products"); }} />
                <MetricCard label="Out of stock" value={summary.out_of_stock_products.toLocaleString()}
                  detail="Zero quantity items" icon={AlertTriangle} color="icon-rose"
                  onClick={() => { setStatusFilter("out"); setActive("products"); }} />
              </section>

              <section id="analytics" className="dashboard-primary-grid mt-6">
                <article className="panel dashboard-chart-panel">
                  <SectionHeading eyebrow="PERFORMANCE ANALYTICS" title="Inventory Overview" detail="Daily stock value and units · last 30 days" />
                  <p className="mb-1 mt-1 text-[11px] text-slate-400">Value uses current unit prices; historical prices are not stored.</p>
                  <InventoryOverviewChart data={summary.inventory_trend_30d} />
                </article>
                <article className="panel dashboard-alert-panel">
                  <SectionHeading eyebrow="ATTENTION REQUIRED" title="Stock Alerts"
                    detail={`${summary.replenishment.length} products at or below reorder level`} />
                  <div className="dashboard-alert-summary">
                    <div><span className="alert-dot alert-dot-amber" /><span>Low stock</span><strong>{summary.low_stock_products.toLocaleString()}</strong></div>
                    <div><span className="alert-dot alert-dot-red" /><span>Out of stock</span><strong>{summary.out_of_stock_products.toLocaleString()}</strong></div>
                  </div>
                  <div className="dashboard-alert-list">
                    {summary.replenishment.length === 0 ? (
                      <div className="empty-state">
                        <Check size={25} />
                        <p className="mt-3 font-semibold text-slate-800">All stock levels look good</p>
                        <p className="mt-1 text-sm text-slate-500">No products currently need replenishment.</p>
                      </div>
                    ) : summary.replenishment.slice(0, 4).map(product => (
                      <div className="dashboard-alert-item" key={product.id}>
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-sm font-semibold text-slate-800">{product.name}</p>
                          <p className="mt-1 text-xs text-slate-400">{product.sku} · Reorder at {product.reorder_level}</p>
                        </div>
                        <div className="text-right">
                          <strong className={product.quantity_on_hand === 0 ? "text-rose-700" : "text-amber-700"}>{product.quantity_on_hand} left</strong>
                          <button className="dashboard-receive-link"
                            onClick={() => setStockProduct(products.find(item => item.id === product.id) ?? product)}>Receive stock</button>
                        </div>
                      </div>
                    ))}
                  </div>
                  <button className="dashboard-view-all"
                    onClick={() => { setStatusFilter("attention"); setActive("products"); }}>
                    View all stock alerts <ChevronRight size={15} />
                  </button>
                </article>
              </section>

              <section id="inventory" className="dashboard-secondary-grid mt-5">
                <article className="panel">
                  <SectionHeading eyebrow="PRODUCT PERFORMANCE" title="Top Products" detail="Highest current inventory value · actual units on hand" />
                  <TopProductsChart products={topProducts} />
                </article>
                <article className="panel">
                  <SectionHeading eyebrow="STOCK HEALTH" title="Inventory Health"
                    detail={`${total.toLocaleString()} active products by current stock status`} />
                  {total === 0 ? (
                    <div className="empty-state">
                      <Boxes size={26} />
                      <p className="mt-3 font-semibold text-slate-800">Your inventory is ready to take shape</p>
                      <p className="mt-1 max-w-sm text-sm text-slate-500">Add products to see stock health and inventory distribution.</p>
                    </div>
                  ) : (
                    <>
                      <div className="inventory-health-bar dashboard-health-bar mt-8" role="img"
                        aria-label={`Inventory health: ${summary.healthy_products} healthy, ${summary.low_stock_products} low stock, ${summary.out_of_stock_products} out of stock`}>
                        {stockStatus.map(item => (
                          <div key={item.label} title={`${item.label}: ${item.count} products`}
                            className={`${item.color} transition-all duration-500`}
                            style={{ width: `${(item.count / total) * 100}%` }} />
                        ))}
                      </div>
                      <div className="mt-6 grid gap-3 sm:grid-cols-3">
                        {stockStatus.map(item => (
                          <div key={item.label} className="health-stat">
                            <div className="flex items-center gap-2">
                              <i className={`h-2 w-2 rounded-full ${item.color}`} />
                              <span className="text-xs font-medium text-slate-500">{item.label}</span>
                            </div>
                            <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">{item.count.toLocaleString()}</p>
                            <p className={`mt-1 text-xs font-medium ${item.text}`}>{total ? Math.round(item.count / total * 100) : 0}% of catalog</p>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </article>
              </section>

              <section id="movements" className="panel mt-5 dashboard-activity-panel">
                <SectionHeading eyebrow="RECENT TRANSACTIONS" title="Recent Activity"
                  detail={`Last 30 days · ${summary.stock_received_30d.toLocaleString()} received and ${summary.stock_removed_30d.toLocaleString()} removed`} />
                {summary.recent_movements.length === 0 ? (
                  <div className="empty-state">
                    <Activity size={26} />
                    <p className="mt-3 font-semibold text-slate-800">No activity recorded yet</p>
                    <p className="mt-1 text-sm text-slate-500">Stock receipts and removals will appear here.</p>
                  </div>
                ) : (
                  <div className="mt-4 overflow-x-auto">
                    <table className="dashboard-activity-table w-full text-left">
                      <thead><tr><th>PRODUCT</th><th>TRANSACTION</th><th>USER</th><th>DATE</th><th className="text-right">QUANTITY</th></tr></thead>
                      <tbody>
                        {summary.recent_movements.slice(0, 8).map((movement: StockMovement) => (
                          <tr key={movement.id}>
                            <td><span className="font-semibold text-slate-800">{movement.product_name}</span></td>
                            <td><span className={`dashboard-movement-type ${movement.delta > 0 ? "movement-in" : "movement-out"}`}>{movement.reason}</span></td>
                            <td>{movement.user_email ?? "Unknown user"}</td>
                            <td>{new Date(movement.created_at).toLocaleDateString()}</td>
                            <td className={`text-right font-semibold ${movement.delta > 0 ? "text-emerald-700" : "text-rose-700"}`}>{movement.delta > 0 ? "+" : ""}{movement.delta}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>

              <footer className="flex flex-wrap items-center justify-between gap-2 py-7 text-[11px] text-slate-400">
                <span>© {new Date().getFullYear()} Stockwise Inventory</span>
                <span>Live database data · {user.role.toLowerCase()} access</span>
              </footer>
            </>
          )}
        </main>
      </div>

      {productDialog !== null && (
        <ProductDialog
          product={productDialog === "new" ? null : productDialog}
          onClose={() => setProductDialog(null)}
          onSave={saveProduct}
        />
      )}
      {stockProduct && (
        <StockDialog product={stockProduct}
          onClose={() => setStockProduct(null)} onSave={saveStock} />
      )}
      {historyProduct && (
        <HistoryDialog product={historyProduct} onClose={() => setHistoryProduct(null)} />
      )}
      {supplierDialog !== null && (
        <SupplierDialog
          supplier={supplierDialog === "new" ? null : supplierDialog}
          onClose={() => setSupplierDialog(null)}
          onSave={saveSupplier}
        />
      )}
      {orderDialog && (
        <PurchaseOrderDialog
          suppliers={suppliers}
          products={products}
          onClose={() => setOrderDialog(false)}
          onSave={savePurchaseOrder}
        />
      )}
    </div>
  );
}