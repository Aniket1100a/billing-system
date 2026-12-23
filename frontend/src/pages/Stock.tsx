import { Plus, Search, Package, Pencil, Filter } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { Category, Page, Product } from '../api'
import { ErrorBox, Field, PageHeader, Input, Select, Button, Card, Badge } from '../components/ui'

export default function Stock() {
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [search, setSearch] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingProduct, setEditingProduct] = useState<Product | null>(null)
  const [error, setError] = useState('')

  const [filterType, setFilterType] = useState<'ALL' | 'LOW' | 'OUT'>('ALL')
  const [categoryFilter, setCategoryFilter] = useState('')

  const load = useCallback(async () => {
    try {
      const [p, c] = await Promise.all([
        api<Page<Product>>(`/inventory/products/?page_size=500&search=${encodeURIComponent(search)}${categoryFilter ? `&category=${encodeURIComponent(categoryFilter)}` : ''}${filterType === 'LOW' ? '&low_stock=1' : ''}`),
        api<Category[]>('/inventory/categories/'),
      ])
      setProducts(p.results)
      setCategories(c)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load products.')
    }
  }, [search, categoryFilter, filterType])

  useEffect(() => {
    const t = setTimeout(load, 250) // wait a moment while the user is typing
    return () => clearTimeout(t)
  }, [load])

  const visibleProducts = filterType === 'OUT'
    ? products.filter(p => parseFloat(p.current_stock_base_units || '0') <= 0)
    : products

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <PageHeader title="Stock & Products" subtitle="Manage your inventory and categories">
        <Button size="sm" onClick={() => { setEditingProduct(null); setShowForm(!showForm) }}>
          <Plus size={16} className={showForm ? 'rotate-45 transition-transform' : 'transition-transform'} />
          {showForm ? 'Cancel' : 'Add Product'}
        </Button>
      </PageHeader>

      <div className="space-y-4 px-4 md:px-6">
        <ErrorBox message={error} />

        {(showForm || editingProduct) && (
          <div className="animate-in slide-in-from-top-4 fade-in duration-300">
            <QuickAdd
              categories={categories}
              product={editingProduct}
              onSaved={() => { setShowForm(false); setEditingProduct(null); load() }}
              onCancel={() => { setShowForm(false); setEditingProduct(null) }}
              onCategoryAdded={load}
            />
          </div>
        )}

        <Card className="overflow-hidden shadow-sm">
          <div className="border-b border-slate-100 bg-slate-50/50 p-3">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div className="relative w-full max-w-md">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
                <Input
                  className="pl-9 shadow-sm border-slate-200 text-sm"
                  placeholder="Search products by name or code..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="flex items-center gap-1.5 text-slate-500 text-xs font-semibold mr-1">
                  <Filter size={14} /> Filter
                </div>

                <Select
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value)}
                  className="h-9 w-full sm:w-40"
                >
                  <option value="">All Categories</option>
                  {categories.map(category => (
                    <option key={category.id} value={String(category.id)}>{category.name}</option>
                  ))}
                </Select>

                <div className="flex items-center gap-1 rounded-lg bg-slate-200/60 p-1 text-xs font-semibold">
                  {([
                    ['ALL', 'All'],
                    ['LOW', 'Low Stock'],
                    ['OUT', 'Out of Stock'],
                  ] as const).map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      onClick={() => setFilterType(value)}
                      className={`px-3 py-1.5 rounded-md transition-all ${filterType === value ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                {(filterType !== 'ALL' || categoryFilter) && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    className="h-9"
                    onClick={() => { setFilterType('ALL'); setCategoryFilter('') }}
                  >
                    Clear
                  </Button>
                )}
              </div>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/80 text-slate-500 border-b border-slate-200 uppercase tracking-wider text-[10px] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Product Name</th>
                  <th className="px-4 py-2.5">Category</th>
                  <th className="px-4 py-2.5 text-right">In Stock</th>
                  <th className="px-4 py-2.5 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {visibleProducts.map((p) => (
                  <tr key={p.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-sky-50 text-sky-600">
                          <Package size={14} />
                        </div>
                        <div>
                          <span className="block font-medium text-slate-900 leading-tight">{p.name}</span>
                          <span className="block text-[11px] text-slate-400">Stock: {p.stock_display}</span>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant="default">{p.category_name}</Badge>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Badge variant={p.is_low_stock ? 'danger' : 'success'} className="font-semibold">
                        {p.stock_display}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <Button variant="ghost" size="sm" onClick={() => {
                        setEditingProduct(p)
                        setShowForm(true)
                      }}>
                        <Pencil className="h-4 w-4" />
                      </Button>
                    </td>
                  </tr>
                ))}
                {visibleProducts.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-10 text-center">
                      <div className="flex flex-col items-center justify-center text-slate-400">
                        <Package size={24} className="mb-2 opacity-50" />
                        <p className="text-sm">No products found.</p>
                        <p className="text-[11px] mt-1">Try adjusting your search or add a new product.</p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  )
}

function QuickAdd({ categories, product, onSaved, onCancel, onCategoryAdded }: {
  categories: Category[]
  product?: Product | null
  onSaved: () => void
  onCancel: () => void
  onCategoryAdded: () => void
}) {
  const [f, setF] = useState({
    name: product?.name || '',
    category: product ? String(product.category) : '',
    base_unit: product?.base_unit || 'Piece',
    sub_pack_unit: product?.sub_pack_unit || '',
    sub_conversion_factor: product?.sub_conversion_factor || '',
    pack_unit: product?.pack_unit || '',
    conversion_factor: product?.conversion_factor || '',
    min_stock_threshold: product?.min_stock_threshold || '',
    is_active: product?.is_active ?? true,
  })
  const [newCategory, setNewCategory] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: 'name' | 'category' | 'base_unit' | 'sub_pack_unit' | 'sub_conversion_factor' | 'pack_unit' | 'conversion_factor' | 'min_stock_threshold') => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function addCategory() {
    if (!newCategory.trim()) return
    try {
      const c = await api<Category>('/inventory/categories/', { method: 'POST', body: { name: newCategory } })
      setNewCategory('')
      setF((prev) => ({ ...prev, category: String(c.id) }))
      onCategoryAdded()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add category.')
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    const body: Record<string, unknown> = {
      name: f.name, category: Number(f.category), base_unit: f.base_unit,
      sub_pack_unit: f.sub_pack_unit || null,
      pack_unit: f.pack_unit || null,
      min_stock_threshold: f.min_stock_threshold || '0',
      is_active: f.is_active,
    }
    if (f.sub_pack_unit) body.sub_conversion_factor = f.sub_conversion_factor || '1'
    if (f.pack_unit) body.conversion_factor = f.conversion_factor || '1'

    try {
      await api(product ? `/inventory/products/${product.id}/` : '/inventory/products/', {
        method: product ? 'PATCH' : 'POST',
        body,
      })
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the product.')
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    setF({
      name: product?.name || '',
      category: product ? String(product.category) : '',
      base_unit: product?.base_unit || 'Piece',
      sub_pack_unit: product?.sub_pack_unit || '',
      sub_conversion_factor: product?.sub_conversion_factor || '',
      pack_unit: product?.pack_unit || '',
      conversion_factor: product?.conversion_factor || '',
      min_stock_threshold: product?.min_stock_threshold || '',
      is_active: product?.is_active ?? true,
    })
  }, [product])

  return (
    <Card className="p-5 border-sky-100 bg-sky-50/20">
      <form onSubmit={submit} className="space-y-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">{product ? 'Edit Product' : 'Add New Product'}</h2>
          <p className="text-xs text-slate-500 mt-0.5">{product ? 'Update the product details and inventory configuration.' : 'Fill in the details below to add a new product to your inventory.'}</p>
        </div>

        <ErrorBox message={error} />

        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Product Name">
            <Input value={f.name} onChange={set('name')} autoFocus placeholder="e.g. 1-inch Cello Tape" />
          </Field>

          <div className="space-y-2 border-l-0 border-t md:border-l md:border-t-0 border-slate-200 pt-3 md:pt-0 md:pl-5">
            <Field label="Category">
              <Select value={f.category} onChange={set('category')}>
                <option value="">Select a category...</option>
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
            <div className="flex gap-2 items-end">
              <Field label="Or Quick Add Category">
                <Input placeholder="New category name" value={newCategory} onChange={(e) => setNewCategory(e.target.value)} />
              </Field>
              <Button type="button" variant="secondary" onClick={addCategory} disabled={!newCategory.trim()}>
                Add
              </Button>
            </div>
          </div>
        </div>

        <div className="rounded-lg bg-white p-4 border border-slate-100 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-700 mb-3">Multi-Unit Packaging Config</h3>
          <div className="grid gap-3 md:grid-cols-3">
            <Field label="Smallest Unit (Base)" hint="e.g. Piece, Kg, Meter">
              <Select value={f.base_unit} onChange={set('base_unit')}>
                <option value="Piece">Piece</option>
                <option value="Roll">Roll</option>
                <option value="Kg">Kg</option>
                <option value="Meter">Meter</option>
                <option value="Packet">Packet</option>
              </Select>
            </Field>

            <Field label="Middle Pack Unit (Optional)" hint="e.g. Roll, Packet">
              <Select value={f.sub_pack_unit} onChange={set('sub_pack_unit')}>
                <option value="">None</option>
                <option value="Roll">Roll</option>
                <option value="Packet">Packet</option>
                <option value="Bundle">Bundle</option>
                <option value="Box">Box</option>
              </Select>
            </Field>

            {f.sub_pack_unit && (
              <Field label={`Items in 1 ${f.sub_pack_unit}`} hint={`In ${f.base_unit}s`}>
                <Input type="number" step="0.01" min="0" inputMode="decimal" value={f.sub_conversion_factor} onChange={(e) => {
                  const val = parseFloat(e.target.value)
                  if (val < 0) setF({ ...f, sub_conversion_factor: '0' })
                  else setF({ ...f, sub_conversion_factor: e.target.value })
                }} placeholder="6" />
              </Field>
            )}

            <Field label="Outer Pack Unit (Optional)" hint="e.g. Box, Carton, Crate">
              <Select value={f.pack_unit} onChange={set('pack_unit')}>
                <option value="">None</option>
                <option value="Box">Box</option>
                <option value="Bundle">Bundle</option>
                <option value="Carton">Carton</option>
                <option value="Crate">Crate</option>
              </Select>
            </Field>

            {f.pack_unit && (
              <Field label={`Items in 1 ${f.pack_unit}`} hint={`In ${f.base_unit}s`}>
                <Input type="number" step="0.01" min="0" inputMode="decimal" value={f.conversion_factor} onChange={(e) => {
                  const val = parseFloat(e.target.value)
                  if (val < 0) setF({ ...f, conversion_factor: '0' })
                  else setF({ ...f, conversion_factor: e.target.value })
                }} placeholder="60" />
              </Field>
            )}

            <Field label="Low Stock Alert At" hint={`In ${f.base_unit || 'units'}`}>
              <Input type="number" step="0.01" min="0" inputMode="decimal" value={f.min_stock_threshold} onChange={(e) => {
                const val = parseFloat(e.target.value)
                if (val < 0) setF({ ...f, min_stock_threshold: '0' })
                else setF({ ...f, min_stock_threshold: e.target.value })
              }} placeholder="5" />
            </Field>
          </div>
        </div>

        {product && (
          <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
            <input
              type="checkbox"
              checked={f.is_active}
              onChange={e => setF(prev => ({ ...prev, is_active: e.target.checked }))}
              className="h-4 w-4 rounded border-slate-300"
            />
            Active product
          </label>
        )}

        <div className="flex justify-end gap-2 pt-1">
          {product && <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>}
          <Button disabled={busy || !f.name || !f.category} className="w-full md:w-auto">
            {busy ? 'Saving...' : product ? 'Save Changes' : 'Save Product'}
          </Button>
        </div>
      </form>
    </Card>
  )
}
