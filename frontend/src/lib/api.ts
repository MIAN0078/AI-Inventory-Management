export type Role = "ADMIN" | "STAFF";

export type User = {
  id: number;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
};

export type Product = {
  id: number;
  sku: string;
  name: string;
  description: string | null;
  category: string | null;
  unit_price: string;
  cost_price: string | null;
  supplier_name: string | null;
  quantity_on_hand: number;
  reorder_level: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type ProductInput = {
  sku: string;
  name: string;
  description: string | null;
  category: string | null;
  unit_price: string;
  cost_price: string | null;
  supplier_name: string | null;
  reorder_level: number;
  initial_stock?: number;
};

export type SessionResponse = { user: User };

export type StockMovement = {
  id: number;
  product_id: number;
  product_name: string;
  sku: string;
  user_email: string | null;
  delta: number;
  quantity_after: number;
  reason: string;
  created_at: string;
};

export type StockHistoryItem = {
  id: number;
  product_id: number;
  user_id: number | null;
  user_email: string | null;
  delta: number;
  quantity_after: number;
  reason: string;
  created_at: string;
};

export type TopProduct = Product & { inventory_value: string };
export type InventoryTrendPoint = { date: string; total_units: number; inventory_value: string };

export type InventorySummary = {
  total_products: number;
  total_units: number;
  inventory_value: string;
  average_unit_value: string;
  stock_received_30d: number;
  stock_removed_30d: number;
  movements_30d: number;
  healthy_products: number;
  low_stock_products: number;
  out_of_stock_products: number;
  recent_movements: StockMovement[];
  top_products: TopProduct[];
  replenishment: Product[];
  inventory_trend_30d: InventoryTrendPoint[];
};

export type ForecastHorizon = 7 | 15 | 30;
export type ProductForecast = {
  product_id: number;
  sku: string;
  name: string;
  current_stock_units: number;
  reorder_level: number;
  forecast_status: "available" | "unavailable";
  unavailable_reason: string | null;
  history_days: number;
  latest_demand_date: string | null;
  horizon_days: ForecastHorizon;
  predicted_demand_units: number | null;
  estimated_stock_after_horizon: number | null;
  uncovered_demand_units: number | null;
  stockout_risk: "low" | "watch" | "high" | null;
  suggested_reorder_units: number | null;
  evaluation_holdout_days: number | null;
  evaluation_mae_units: number | null;
  evaluation_wape_percent: number | null;
};
export type ForecastSummary = {
  model_name: string;
  model_version: string;
  model_status: "ready" | "awaiting_demand_data";
  horizon_days: ForecastHorizon;
  total_active_products: number;
  forecastable_products: number;
  unavailable_products: number;
  demand_observation_count: number;
  latest_demand_date: string | null;
  predicted_demand_units: number | null;
  high_stockout_risk_products: number | null;
  suggested_reorder_units: number | null;
  evaluation_method: string;
  products: ProductForecast[];
};
export type ForecastPoint = { date: string; actual_units: number | null; predicted_units: number | null };
export type ProductForecastDetail = ProductForecast & {
  demand_history: ForecastPoint[];
  daily_forecast: ForecastPoint[];
};
export type DemandObservationInput = { sku: string; demand_date: string; units: number; source: string };

const apiUrl = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await fetch(`${apiUrl}${path}`, {
    ...init,
    credentials: "include",
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      detail?: string | { msg?: string }[];
    } | null;
    const detail = Array.isArray(body?.detail)
      ? body.detail.map((issue) => issue.msg ?? "Invalid input").join("; ")
      : body?.detail;
    throw new Error(detail ?? `Request failed (${response.status})`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const signIn = (email: string, password: string) =>
  request<SessionResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

export const setupAdmin = (email: string, password: string) =>
  request<SessionResponse>("/auth/setup", {
    method: "POST",
    body: JSON.stringify({ email, password, role: "ADMIN" }),
  });

export const getCurrentUser = () => request<User>("/auth/me");

export async function listProducts(search = "") {
  const products: Product[] = [];
  let skip = 0;
  while (true) {
    const page = await request<Product[]>(
      `/products?skip=${skip}&limit=200${search ? `&search=${encodeURIComponent(search)}` : ""}`,
    );
    products.push(...page);
    if (page.length < 200) return products;
    skip += page.length;
  }
}

export const getInventorySummary = () => request<InventorySummary>("/dashboard/summary");

export const getForecastSummary = (horizon: ForecastHorizon) =>
  request<ForecastSummary>(`/forecasting/summary?horizon_days=${horizon}`);

export const getProductForecast = (productId: number, horizon: ForecastHorizon) =>
  request<ProductForecastDetail>(`/forecasting/products/${productId}?horizon_days=${horizon}`);

export const importDemandObservations = (observations: DemandObservationInput[]) =>
  request<{ imported_count: number; earliest_date: string; latest_date: string }>("/forecasting/demand", {
    method: "POST",
    body: JSON.stringify({ observations }),
  });

export const listStockMovements = (productId: number, skip = 0, limit = 50) =>
  request<StockHistoryItem[]>(`/products/${productId}/adjustments?skip=${skip}&limit=${limit}`);

export const createProduct = (product: ProductInput) =>
  request<Product>("/products", { method: "POST", body: JSON.stringify(product) });

export const updateProduct = (id: number, product: Partial<ProductInput>) =>
  request<Product>(`/products/${id}`, { method: "PATCH", body: JSON.stringify(product) });

export const deleteProduct = (id: number) => request<void>(`/products/${id}`, { method: "DELETE" });

export const adjustStock = (id: number, delta: number, reason: string) =>
  request<StockHistoryItem>(`/products/${id}/adjustments`, {
    method: "POST",
    body: JSON.stringify({ delta, reason }),
  });

export const signOut = () => request<void>("/auth/logout", { method: "POST" });

export type Supplier = {
  id: number;
  name: string;
  contact_person: string | null;
  email: string | null;
  phone: string | null;
  address: string | null;
  notes: string | null;
  is_active: boolean;
};

export type SupplierInput = {
  name: string;
  contact_person?: string | null;
  email?: string | null;
  phone?: string | null;
  address?: string | null;
  notes?: string | null;
};

export type PurchaseOrderStatus =
  | "DRAFT"
  | "ORDERED"
  | "PARTIALLY_RECEIVED"
  | "RECEIVED"
  | "CANCELLED";

export type PurchaseOrderItem = {
  id: number;
  product_id: number;
  ordered_quantity: number;
  received_quantity: number;
  unit_cost: string;
};

export type PurchaseOrder = {
  id: number;
  supplier_id: number;
  order_number: string;
  status: PurchaseOrderStatus;
  order_date: string;
  expected_date: string | null;
  notes: string | null;
  total_amount: string;
  items: PurchaseOrderItem[];
};

export type PurchaseOrderInput = {
  supplier_id: number;
  order_number: string;
  order_date: string;
  expected_date?: string | null;
  notes?: string | null;
  items: {
    product_id: number;
    ordered_quantity: number;
    unit_cost: string;
  }[];
};

// Suppliers
export const listSuppliers = (includeInactive = false) =>
  request<Supplier[]>(`/suppliers?include_inactive=${includeInactive}`);

export const createSupplier = (supplier: SupplierInput) =>
  request<Supplier>("/suppliers", {
    method: "POST",
    body: JSON.stringify(supplier),
  });

export const updateSupplier = (id: number, supplier: Partial<SupplierInput>) =>
  request<Supplier>(`/suppliers/${id}`, {
    method: "PATCH",
    body: JSON.stringify(supplier),
  });

export const deactivateSupplier = (id: number) =>
  request<Supplier>(`/suppliers/${id}`, { method: "DELETE" });

// Purchase Orders
export const listPurchaseOrders = () =>
  request<PurchaseOrder[]>("/purchase-orders");

export const getPurchaseOrder = (id: number) =>
  request<PurchaseOrder>(`/purchase-orders/${id}`);

export const createPurchaseOrder = (order: PurchaseOrderInput) =>
  request<PurchaseOrder>("/purchase-orders", {
    method: "POST",
    body: JSON.stringify(order),
  });

export const updatePurchaseOrderStatus = (
  id: number,
  status: "ORDERED" | "CANCELLED",
) =>
  request<PurchaseOrder>(`/purchase-orders/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });

export const receivePurchaseOrderItem = (
  orderId: number,
  itemId: number,
  quantityReceived: number,
  notes?: string,
) =>
  request<PurchaseOrder>(
    `/purchase-orders/${orderId}/items/${itemId}/receive`,
    {
      method: "POST",
      body: JSON.stringify({
        quantity_received: quantityReceived,
        notes: notes ?? null,
      }),
    },
  );

