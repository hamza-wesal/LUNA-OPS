# Orbit test fixtures

- `cache/*.csv` - REAL rows excerpted from CelesTrak downloads (GP groups, SATCAT,
  SOCRATES Plus); retrieval time and source URL are in each `.meta.json` sidecar.
- `synthetic_large_ids.csv` - SYNTHETIC. Invented catalog numbers (above 99999 and
  above python-sgp4's 339999 Alpha-5 ceiling) and invented names; not real objects.
