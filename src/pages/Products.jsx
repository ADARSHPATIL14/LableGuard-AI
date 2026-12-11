import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { Package, Search, ScanLine, Plus } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { ProductCard } from '../components/ProductCard';
import { EmptyState } from '../components/EmptyState';
import { Modal } from '../components/Modal';
import { PRODUCT_CATEGORIES } from '../data/mockData';
import { api } from '../services/api';
import { useApp } from '../context/useApp';

export function Products() {
  const { addToast } = useApp();
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');

  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newBrand, setNewBrand] = useState('');
  const [newCategory, setNewCategory] = useState(PRODUCT_CATEGORIES[0]);
  const [newManufacturer, setNewManufacturer] = useState('');
  const [newSku, setNewSku] = useState('');
  const [saving, setSaving] = useState(false);

  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let active = true;
    async function loadProducts() {
      setLoading(true);
      try {
        const params = {};
        if (search.trim()) params.search = search.trim();
        if (category !== 'All') params.category = category;
        const res = await api.products.list(params);
        if (active) setProducts(res.data?.products || []);
      } catch (err) {
        if (active) addToast(err.message || 'Unable to load products.');
      } finally {
        if (active) setLoading(false);
      }
    }
    loadProducts();
    return () => {
      active = false;
    };
  }, [search, category, reloadTick, addToast]);

  const handleCreateProduct = async (e) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setSaving(true);
    try {
      await api.products.create({
        product_name: newName.trim(),
        brand_name: newBrand.trim(),
        category: newCategory,
        manufacturer: newManufacturer.trim(),
        sku: newSku.trim(),
      });
      setCreateOpen(false);
      setNewName('');
      setNewBrand('');
      setNewManufacturer('');
      setNewSku('');
      addToast('Product added to catalog.');
      setReloadTick((t) => t + 1);
    } catch (err) {
      addToast(err.message || 'Failed to create product.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <DashboardLayout title="Products">
      <div className="page-header">
        <div>
          <h2 className="page-title">Product Catalog</h2>
          <p className="page-subtitle">
            Manage packaged commodities and review their inspection history.
          </p>
        </div>
        <div className="page-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setCreateOpen(true)}
          >
            <Plus size={16} />
            Add Product
          </button>
          <Link to="/app/new-inspection" className="btn btn-primary">
            <ScanLine size={16} />
            Inspect New Product
          </Link>
        </div>
      </div>

      <div
        className="card"
        style={{
          padding: 14,
          marginBottom: 20,
          display: 'flex',
          gap: 12,
          flexWrap: 'wrap',
          alignItems: 'center',
        }}
      >
        <div style={{ position: 'relative', flex: '1 1 260px' }}>
          <Search
            size={15}
            style={{
              position: 'absolute',
              left: 11,
              top: '50%',
              transform: 'translateY(-50%)',
              color: 'var(--text-muted)',
            }}
          />
          <input
            type="search"
            className="input"
            style={{ paddingLeft: 34 }}
            placeholder="Search products by name, brand, or SKU..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="select"
          style={{ width: 220 }}
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          aria-label="Filter products by category"
        >
          <option value="All">All Categories</option>
          {PRODUCT_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="card card-body" style={{ color: 'var(--text-muted)' }}>
          Loading products...
        </div>
      ) : products.length > 0 ? (
        <div className="products-grid">
          {products.map((product) => (
            <ProductCard key={product.id} product={product} />
          ))}
        </div>
      ) : (
        <div className="card">
          <EmptyState
            icon={Package}
            title="No products yet"
            description="Products are automatically saved when you inspect a label, or you can add one manually."
            action={
              <Link to="/app/new-inspection" className="btn btn-primary">
                Start First Inspection
              </Link>
            }
          />
        </div>
      )}

      <Modal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Add Packaged Product"
        footer={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => setCreateOpen(false)}>
              Cancel
            </button>
            <button
              type="submit"
              form="add-product-form"
              className="btn btn-primary"
              disabled={saving}
            >
              {saving ? 'Saving...' : 'Save Product'}
            </button>
          </>
        }
      >
        <form
          id="add-product-form"
          onSubmit={handleCreateProduct}
          style={{ display: 'flex', flexDirection: 'column', gap: 12 }}
        >
          <div className="form-field">
            <label htmlFor="new-prod-name" className="form-label">
              Product Name
            </label>
            <input
              id="new-prod-name"
              type="text"
              className="input"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="e.g., Butter Crunch Biscuits"
            />
          </div>
          <div className="form-field">
            <label htmlFor="new-prod-cat" className="form-label">
              Category
            </label>
            <select
              id="new-prod-cat"
              className="select"
              value={newCategory}
              onChange={(e) => setNewCategory(e.target.value)}
            >
              {PRODUCT_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>
          <div className="form-field">
            <label htmlFor="new-prod-brand" className="form-label">
              Brand
            </label>
            <input
              id="new-prod-brand"
              type="text"
              className="input"
              value={newBrand}
              onChange={(e) => setNewBrand(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label htmlFor="new-prod-mfg" className="form-label">
              Manufacturer
            </label>
            <input
              id="new-prod-mfg"
              type="text"
              className="input"
              value={newManufacturer}
              onChange={(e) => setNewManufacturer(e.target.value)}
            />
          </div>
          <div className="form-field">
            <label htmlFor="new-prod-sku" className="form-label">
              SKU <span className="form-label-optional">(optional)</span>
            </label>
            <input
              id="new-prod-sku"
              type="text"
              className="input"
              value={newSku}
              onChange={(e) => setNewSku(e.target.value)}
            />
          </div>
        </form>
      </Modal>
    </DashboardLayout>
  );
}
