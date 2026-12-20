window.EDITION = {
  id: "public",
  label: "",
  pres: "pres_data/pres_public.json",
  mapModels: ["zero", "mean", "mom", "arima", "sarima", "sarimax", "lgbm", "ar", "main", "natcombo", "nosplit"],
  modelsOn: ["main", "natcombo", "mom", "mean"],
  soon: ["forecast", "models", "how"],
  designs: ["main", "sfr", "condo", "rent", "raw_main", "cols61", "sfr61", "condo61", "rent61", "raw61"],
};
document.documentElement.dataset.edition = window.EDITION.id;
