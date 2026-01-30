import sys
from pathlib import Path

# 프로젝트 루트 설정
PROJECT_ROOT = Path.cwd().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT.parent))  # main branch utils

# importations
import ee
import geemap
import time
from datetime import datetime
import json
import pprint
# import h3
# # print(h3.cell_to_boundary("8665a00cfffffff"))

print("Earth Engine initialized successfully!")

def get_my_feature_stack(roi):
    """
    1.1 단계의 72개 밴드 생성 로직 완결본
    NDVI, MNDWI, VH 지표의 24개월 시계열 스택을 생성합니다.
    """
    # 1. ESA WorldCover 10m 마스크 설정 (농경지 및 습지): v200, 2021 version
    worldcover = ee.ImageCollection("ESA/WorldCover/v200").first().clip(roi)
    mask = worldcover.eq(40).Or(worldcover.eq(90))

    # 2. 날짜 설정 (2020-2021, 24개월)
    start_date = '2020-01-01'
    end_date = '2021-12-31'

    def get_monthly_median(collection, start, end, band_name):
        """ImageCollection을 24밴드 이미지(Monthly Medians)로 변환"""
        months = ee.List.sequence(0, 23)
        start_dt = ee.Date(start)
        
        def make_monthly(n):
            month_start = start_dt.advance(ee.Number(n), 'month')
            month_end = month_start.advance(1, 'month')
            return (collection.filterDate(month_start, month_end)
                    .median()
                    .rename('val'))

        monthly_col = ee.ImageCollection.fromImages(months.map(make_monthly))
        stacked_image = monthly_col.toBands()
        new_names = [f"{band_name}_{i}" for i in range(24)]
        return stacked_image.rename(new_names)

    # 3. 데이터 컬렉션 불러오기
    # Sentinel-2 (NDVI, MNDWI)
    s2 = ee.ImageCollection("COPERNICUS/S2_HARMONIZED").filterBounds(roi)
    s2_indices = s2.map(lambda img: img.addBands(img.normalizedDifference(['B8', 'B4']).rename('NDVI')) \
                                      .addBands(img.normalizedDifference(['B3', 'B11']).rename('MNDWI')))

    # Sentinel-1 (VH)
    s1 = ee.ImageCollection('COPERNICUS/S1_GRD').filterBounds(roi) \
           .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH')) \
           .select('VH')

    # 4. 각 지표별 24밴드 스택 생성
    ndvi_stack = get_monthly_median(s2_indices.select('NDVI'), start_date, end_date, 'NDVI')
    mndwi_stack = get_monthly_median(s2_indices.select('MNDWI'), start_date, end_date, 'MNDWI')
    vh_stack = get_monthly_median(s1, start_date, end_date, 'VH')

    # 5. 모든 밴드 결합 및 마스크 적용 (총 72개 밴드)
    feature_stack = ndvi_stack.addBands(mndwi_stack).addBands(vh_stack).updateMask(mask)
    
    return feature_stack