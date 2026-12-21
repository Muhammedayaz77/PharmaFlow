import { API_BASE_URL } from '../API/apiConfig.js';

const CURRENT_SHOP_KEY = 'hindPharmaCurrentShop';
const DEFAULT_TENANTS = [
  {id:1,slug:'hind-pharma',business_name:'Hind Pharma',subtitle:'Surgical and Generic Medicine Distributor',address:'Shop No. 2, Tipu Sultan Road, Quadri Colony, Nanded-431604.',phone:'9028773301',email:'hindpharma07@gmail.com',dl_20b:'MH-NAN-20B-455829',dl_21b:'MH-NAN-21B-455830',fssai:'',gstin:'27BFSPA3240L1ZB',logo:'../Assets/Images/hind-pharma-default.svg',barcode:'',upi:'HINDPHARMA2022@SBI',is_active:true},
  {id:2,slug:'india-medical-agency',business_name:'India Medical Agency',subtitle:'Pharmaceutical Distributor',address:'',phone:'',email:'',logo:'../Assets/Images/india-medical-agency-default.svg',upi:'',is_active:true}
];

function slugFromLocation() {
  const match = location.pathname.match(/\/pharmaflow\/([^/]+)/i);
  if (match) return match[1].toLowerCase();
  const legacy = location.pathname.match(/\/shop\/([^/]+)/i);
  if (legacy) return legacy[1].toLowerCase();
  const query = new URLSearchParams(location.search).get('shop');
  return query?.toLowerCase() || localStorage.getItem(CURRENT_SHOP_KEY) || 'hind-pharma';
}

function isStaticPreview() {
  return location.hostname === 'localhost' ||
    location.hostname === '127.0.0.1' ||
    location.hostname.endsWith('.github.io');
}

export const TenantService = {
  currentSlug() {
    return slugFromLocation();
  },
  current() {
    return DEFAULT_TENANTS.find(t => t.slug === this.currentSlug()) || DEFAULT_TENANTS[0];
  },
  async loadCurrent() {
    const slug = this.currentSlug();
    try {
      const response = await fetch(`${API_BASE_URL}/tenant/${encodeURIComponent(slug)}`, {cache: 'no-store'});
      if (!response.ok) {
        if (response.status === 404) throw new Error('Shop not found.');
        throw new Error(`PharmaFlow API request failed (${response.status}).`);
      }
      const tenant = await response.json();
      localStorage.setItem(CURRENT_SHOP_KEY, tenant.slug);
      return tenant;
    } catch (error) {
      if (!isStaticPreview()) throw error;
      const fallback = this.current();
      if (fallback.slug !== slug) throw new Error('Shop not found.');
      return fallback;
    }
  }
};
