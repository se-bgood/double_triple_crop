"""
This module handles the spatial framework. 
It tessellates the Vietnam boundary into H3 cells and performs a spatial join to attach the province name GDF.

Inputs: H3 Resolution (default: 6), Vietnam Boundary GeoDataFrame
Outputs: H3 GeoDataFrame with H3 cells within Vietnam Boundary with province names each attached.
Also downloads final H3 GeoDataFrame to local computer.
"""

import h3
import geopandas as gpd
from shapely.geometry import Polygon
import pandas as pd
from pathlib import Path


class H3Manager:
    def __init__(self, resolution=6):
        self.res = resolution

    def create_vietnam_h3_grid(self, vn_boundary_gdf):
        """
        Tessellates the provided Vietnam GDF into H3 cells and joins province names.
        """
        # Ensure CRS is WGS84
        vn_gdf = vn_boundary_gdf.to_crs("EPSG:4326")
        
        # 1. Generate H3 IDs within the boundary
        all_cells = []

        for geom in vn_gdf.geometry:
            # Handle both Polygon and MultiPolygon
            if geom.geom_type == 'Polygon':
                coords = [(lat, lng) for lng, lat in geom.exterior.coords]
                all_cells.extend(h3.polygon_to_cells(h3.LatLngPoly(coords), self.res))
            else:
                for poly in geom.geoms:
                    coords = [(lat, lng) for lng, lat in poly.exterior.coords]
                    all_cells.extend(h3.polygon_to_cells(h3.LatLngPoly(coords), self.res))
        
        # 2. Create H3 GeoDataFrame
        unique_cells = list(set(all_cells))
        h3_geoms = [Polygon([(lng, lat) for lat, lng in h3.cell_to_boundary(c)]) for c in unique_cells]
        h3_gdf = gpd.GeoDataFrame({'h3_id': unique_cells}, geometry=h3_geoms, crs="EPSG:4326")
        
        # 3. Spatial Join with Province ('Province')
        # We use 'representative_point' to ensure the join happens at the cell center
        h3_gdf['center_geom'] = h3_gdf.geometry.representative_point()
        joined = gpd.sjoin(h3_gdf.set_geometry('center_geom'), 
                           vn_gdf[['Province', 'geometry']], 
                           how='left', predicate='intersects')
        
        final_gdf = joined.drop(columns=['center_geom', 'index_right']).rename(columns={'Province': 'province'})
        return final_gdf

        # 4. Download final GeoDataFrame 
    def save_h3_gdf(self, gdf, output_path):
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        if path.suffix == '.parquet':
            # GeoParquet is highly recommended for speed and CRS preservation
            gdf.to_parquet(output_path)
        elif path.suffix == '.geojson':
            gdf.to_file(output_path, driver='GeoJSON')
        else:
            # Default to Shapefile if extension is .shp or other
            gdf.to_file(output_path)
            
        print(f"H3 Grid successfully saved to: {output_path}")