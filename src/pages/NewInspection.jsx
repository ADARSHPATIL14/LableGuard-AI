import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { Check, Play } from 'lucide-react';
import { DashboardLayout } from '../layouts/DashboardLayout';
import { UploadZone } from '../components/UploadZone';
import { PRODUCT_CATEGORIES } from '../data/mockData';
import { api } from '../services/api';
import { useApp } from '../context/useApp';

export function NewInspection() {
  const { setPendingUploadJob, addToast } = useApp();
  const navigate = useNavigate();
  const location = useLocation();

  const prefill = location.state || {};

  const [files, setFiles] = useState([]);
  const [category, setCategory] = useState(prefill.category || PRODUCT_CATEGORIES[0]);
  const [productName, setProductName] = useState(prefill.productName || '');
  const [brand, setBrand] = useState(prefill.brand || '');
  const [manufacturer, setManufacturer] = useState(prefill.manufacturer || '');
  const [submitting, setSubmitting] = useState(false);
  const [validationError, setValidationError] = useState('');
  const localPreviews = useRef(new Set());

  useEffect(() => {
    const previews = localPreviews.current;
    return () => {
      previews.forEach((url) => URL.revokeObjectURL(url));
      previews.clear();
    };
  }, []);

  const handleAddFiles = (incoming) => {
    setValidationError('');
    incoming.forEach((item) => localPreviews.current.add(item.previewUrl));
    setFiles((prev) => [...prev, ...incoming]);
  };

  const handleRemoveFile = (id) => {
    const target = files.find((item) => item.id === id);
    if (target) {
      URL.revokeObjectURL(target.previewUrl);
      localPreviews.current.delete(target.previewUrl);
    }
    setFiles((prev) => prev.filter((item) => item.id !== id));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setValidationError('');
    if (files.length === 0) {
      setValidationError('Please upload at least one packaging image (JPG, JPEG, or PNG) before starting.');
      return;
    }

    const formData = new FormData();
    formData.append('category', category);
    if (productName.trim()) formData.append('product_name', productName.trim());
    if (brand.trim()) formData.append('brand', brand.trim());
    if (manufacturer.trim()) formData.append('manufacturer', manufacturer.trim());
    if (prefill.productId) formData.append('product_id', String(prefill.productId));

    files.forEach((item) => {
      if (item.file) {
        formData.append('images', item.file);
      }
    });

    setSubmitting(true);
    try {
      const res = await api.inspections.create(formData);
      const created = res.data.inspection;
      files.forEach((item) => localPreviews.current.delete(item.previewUrl));
      setPendingUploadJob({
        inspectionId: created.id,
        previewImages: files.map((f) => ({ id: f.id, name: f.name, previewUrl: f.previewUrl })),
      });
      addToast('Images uploaded. Reading the product label...');
      navigate(`/app/processing?id=${created.id}`);
    } catch (err) {
      setValidationError(err.message || 'Failed to upload packaging images.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <DashboardLayout title="New Inspection">
      <div className="page-header">
        <div>
          <h2 className="page-title">Analyze a Product Label</h2>
          <p className="page-subtitle">
            Upload photos to read product details and get an ingredient assessment for packaged food.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
        {/* Step 1: Upload Zone */}
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="section-heading">1. Packaging Label Images</h3>
              <p className="section-subheading">
                For packaged food, include the front, full ingredients list, nutrition table, and price or date stamps.
              </p>
            </div>
          </div>
          <div className="card-body">
            <UploadZone
              files={files}
              onAddFiles={handleAddFiles}
              onRemoveFile={handleRemoveFile}
            />
            {validationError && (
              <div className="form-error" style={{ marginTop: 10 }}>
                {validationError}
              </div>
            )}
          </div>
        </section>

        {/* Step 2: Category Selection */}
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="section-heading">2. Product Category</h3>
              <p className="section-subheading">
                Select the product category. Ingredient assessments are available for packaged food.
              </p>
            </div>
          </div>
          <div className="card-body">
            <div className="category-pills" role="radiogroup" aria-label="Product category">
              {PRODUCT_CATEGORIES.map((cat) => {
                const isSelected = category === cat;
                return (
                  <button
                    key={cat}
                    type="button"
                    role="radio"
                    aria-checked={isSelected}
                    className={`category-option ${isSelected ? 'selected' : ''}`}
                    onClick={() => setCategory(cat)}
                  >
                    <span>{cat}</span>
                    {isSelected && <Check size={15} />}
                  </button>
                );
              })}
            </div>
          </div>
        </section>

        {/* Step 3: Optional Product Metadata */}
        <section className="card">
          <div className="card-header">
            <div>
              <h3 className="section-heading">3. Product Information</h3>
              <p className="section-subheading">
                Provide optional reference details to label the inspection record.
              </p>
            </div>
          </div>
          <div className="card-body">
            <div className="form-grid">
              <div className="form-field">
                <label htmlFor="product-name" className="form-label">
                  Product Name <span className="form-label-optional">(optional)</span>
                </label>
                <input
                  id="product-name"
                  type="text"
                  className="input"
                  value={productName}
                  onChange={(e) => setProductName(e.target.value)}
                  placeholder="e.g., Packaged Biscuits — Butter Crunch"
                />
              </div>

              <div className="form-field">
                <label htmlFor="product-brand" className="form-label">
                  Brand <span className="form-label-optional">(optional)</span>
                </label>
                <input
                  id="product-brand"
                  type="text"
                  className="input"
                  value={brand}
                  onChange={(e) => setBrand(e.target.value)}
                  placeholder="e.g., SuryaBake"
                />
              </div>

              <div className="form-field">
                <label htmlFor="product-category-select" className="form-label">
                  Product Category
                </label>
                <select
                  id="product-category-select"
                  className="select"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  {PRODUCT_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label htmlFor="product-manufacturer" className="form-label">
                  Manufacturer <span className="form-label-optional">(optional)</span>
                </label>
                <input
                  id="product-manufacturer"
                  type="text"
                  className="input"
                  value={manufacturer}
                  onChange={(e) => setManufacturer(e.target.value)}
                  placeholder="e.g., ABC Industries Pvt. Ltd."
                />
              </div>
            </div>
          </div>
        </section>

        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
            flexWrap: 'wrap',
          }}
        >
          <span style={{ fontSize: '0.8125rem', color: 'var(--text-muted)' }}>
            Images are validated, stored locally, and processed with PaddleOCR.
          </span>
          <button type="submit" className="btn btn-primary btn-lg" disabled={submitting}>
            <Play size={16} />
            {submitting ? 'Uploading Images...' : 'Analyze Label'}
          </button>
        </div>
      </form>
    </DashboardLayout>
  );
}
