"""
This module selects the 72 spectral bands and the label band from GEE Asset. 
It applies multiple reducers (Mean, SD) for features and a Frequency Histogram for label variable to match H3 units.
"""

import sys
from pathlib import Path
import time

# 프로젝트 루트 설정
current_file = Path(__file__).resolve()
project_root = current_file.parents[4] 
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


import ee
from utils.dk_gee_initialize import initialize_gee
initialize_gee()


class GEEAggregator:
    def __init__(self, asset_id):
        self.asset = ee.Image(asset_id)

    def get_h3_stats_task(self, h3_gdf):
        """
        Creates a GEE Export Task for H3 aggregation.
        """
        # Convert local GDF to GEE FeatureCollection
        features = []
        for _, row in h3_gdf.iterrows():
            # Simplification: Use bbox or center if the polygon is too complex
            geom = ee.Geometry.Polygon(list(row.geometry.exterior.coords))
            features.append(ee.Feature(geom, {
                'h3_id': row['h3_id'],
                'province': str(row['province'])
            }))
        
        fc = ee.FeatureCollection(features)
        
        # 1. Define bands
        spectral_bands = self.asset.select('NDVI_.*|MNDWI_.*|VH_.*')
        label_band = self.asset.select(['label'])              
        
        # 2. Define Reducers
        spectral_reducers = ee.Reducer.mean() \
            .combine(ee.Reducer.stdDev(), "", True) \
            .combine(ee.Reducer.min(), "", True) \
            .combine(ee.Reducer.max(), "", True) \
            .combine(ee.Reducer.median(), "", True)
        
        label_reducer = ee.Reducer.frequencyHistogram().setOutputs(['label_hist'])
        
        # 3. Get Spectral Statistics (x 변수용)
        stats_x = spectral_bands.reduceRegions(
            collection=fc,
            reducer=spectral_reducers,
            scale=10,
            tileScale=4
        )

        # 4. Get Combined Statistics (Use stats_x as input)
        final_stats = label_band.reduceRegions(
            collection=stats_x,
            reducer=label_reducer,
            scale=10,
            tileScale=4
        )
                
        # 5. Calculate Class Ratios from Histogram (Key format fix)
        def finalize_ratios(f):
            hist = ee.Dictionary(f.get('label_hist'))
            
            # total 계산 (float 캐스팅)
            total = ee.Number(hist.values().reduce(ee.Reducer.sum())).float()
            is_valid = total.gt(0)
            
            # 다양한 키 포맷('0' 또는 '0.0')에 대응하여 값을 가져오는 헬퍼 함수
            def get_count(base_key):
                # '0'과 '0.0' 두 가지 경우를 모두 더해서 안전하게 값을 가져옵니다.
                c1 = ee.Number(hist.get(base_key, 0))              # 예: '0'
                c2 = ee.Number(hist.get(base_key + '.0', 0))       # 예: '0.0'
                return c1.add(c2)

            def get_prop(base_key):
                count = get_count(base_key)
                return ee.Number(ee.Algorithms.If(is_valid, count.divide(total), 0))

            # 최종 속성 설정
            return f.set({
                'ratio_0': get_prop('0'),
                'ratio_1': get_prop('1'),
                'ratio_2': get_prop('2'),
                'ratio_3': get_prop('3'),
                'pixel_count': total
            }).copyProperties(f, None, ['label_hist'])

        return final_stats.map(finalize_ratios)