# Reproduce the ward choropleth of population within 5 km.
# Requires: sf, and either tmap or ggplot2.
# From the repo root: Rscript r/reproduce_access_map.R

suppressPackageStartupMessages({
  library(sf)
})

root <- if (file.exists("data/processed/makueni_wards_access.geojson")) {
  "."
} else if (file.exists("../data/processed/makueni_wards_access.geojson")) {
  ".."
} else {
  stop("Run this script from the repository root.")
}

wards <- st_read(file.path(root, "data/processed/makueni_wards_access.geojson"), quiet = TRUE)
wards_utm <- st_transform(wards, 21037)
out <- file.path(root, "maps/r_pct_within_5km.png")
dir.create(file.path(root, "maps"), showWarnings = FALSE)

if (requireNamespace("tmap", quietly = TRUE)) {
  library(tmap)
  tmap_mode("plot")
  m <- tm_shape(wards_utm) +
    tm_polygons("pct_within_5km", palette = "RdYlGn", title = "% within 5 km") +
    tm_layout(title = "Makueni wards: population within 5 km of a facility",
              frame = FALSE)
  tmap_save(m, out, width = 1800, height = 2000, dpi = 160)
} else {
  png(out, width = 1400, height = 1600, res = 140)
  vals <- wards_utm$pct_within_5km
  brks <- unique(as.numeric(quantile(vals, probs = seq(0, 1, length.out = 6), na.rm = TRUE)))
  plot(wards_utm["pct_within_5km"],
       main = "Makueni wards: % population within 5 km",
       breaks = brks,
       pal = hcl.colors(max(length(brks) - 1, 1), "RdYlGn"),
       border = "grey30",
       key.pos = 4)
  dev.off()
  message("tmap is not installed; used base sf plotting. Install tmap to match the preferred style.")
}

message("Wrote ", out)
