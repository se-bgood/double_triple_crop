import os
import numpy as np
import sys
from pathlib import Path

current_file = Path(__file__).resolve()
project_root = current_file.parents[3] # 상위로 두 단계 이동 (폴더 구조에 맞춰 숫자 조절)

# 2. 프로젝트 루트와 utils가 포함된 경로를 sys.path 맨 앞에 추가
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))


import os
import sys
import rasterio
import geopandas as gpd
from pathlib import Path
from shapely.geometry import box
from utils.boundaries import VietnamBoundaryLoader # utils 경로 설정이 완료되었다고 가정

def get_integrated_filtered_tifs(tif_dir):
    # 1. VietnamBoundaryLoader 초기화 및 데이터 로드
    print("⏳ 베트남 경계 데이터를 불러오는 중...")
    loader = VietnamBoundaryLoader()
    vietnam_data = loader.get_boundary() # FeatureCollection(dict) 반환

    # 2. GeoJSON 데이터를 GeoDataFrame으로 변환 및 통합
    # FeatureCollection 구조를 처리하기 위해 from_features 사용
    boundary_gdf = gpd.GeoDataFrame.from_features(vietnam_data)
    
    # 좌표계 설정 (WGS84)
    if boundary_gdf.crs is None:
        boundary_gdf.set_crs('EPSG:4326', inplace=True)
    
    # 모든 행정구역을 하나의 폴리곤으로 병합 (필터링 속도 향상)
    vietnam_union = boundary_gdf.unary_union
    print("✅ 베트남 통합 경계 생성 완료.")

    # 3. TIF 파일 필터링 시작
    target_tifs = []
    tif_files = [f for f in os.listdir(tif_dir) if f.endswith('.tif')]
    
    print(f"🔍 총 {len(tif_files)}개 파일 분석 중...")

    for file_name in tif_files:
        file_path = os.path.join(tif_dir, file_name)
        
        try:
            with rasterio.open(file_path) as src:
                # TIF 파일의 경계(Bounds)를 가져와 사각형 생성
                left, bottom, right, top = src.bounds
                tif_box = box(left, bottom, right, top)
                
                # 베트남 통합 경계와 TIF 박스가 겹치는지 확인
                if tif_box.intersects(vietnam_union):
                    # 실제 교차 면적이 0보다 큰지 재확인
                    if tif_box.intersection(vietnam_union).area > 0:
                        target_tifs.append(file_name)
                        print(f"   📍 [선정] {file_name}")
        except Exception as e:
            print(f"   ⚠️ {file_name} 처리 중 오류: {e}")

    print(f"\n🎯 필터링 결과: {len(target_tifs)}/{len(tif_files)} 개의 파일이 베트남 영역에 포함됩니다.")
    return sorted(target_tifs)

# --- 메인 실행부 ---
if __name__ == "__main__":
    # 경로 설정 (본인의 환경에 맞게 조정)
    TIF_DIRECTORY = '/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/data/raw/GEE_SEA_Rice_Ci10_20250110'
    
    selected_list = get_integrated_filtered_tifs(TIF_DIRECTORY)
    
    print("\n📦 GEE에 업로드할 최종 파일 리스트:")
    for i, name in enumerate(selected_list):
        print(f"{i+1}. {name}")

import pandas as pd
import re
numbers = []
for f in selected_list:
    match = re.search(r'_(\d+)\.tif$', f) # 파일 끝의 '_숫자.tif' 패턴 탐색
    if match:
        numbers.append(match.group(1))
    else:
        numbers.append("0")

# 1. 파일 리스트를 데이터프레임으로 변환
df_selected = pd.DataFrame({
    'file_name': selected_list,
    'number' : numbers
})

# 2. CSV 파일로 저장 (파일명: selected_tif_list.csv)
# utf-8-sig는 엑셀에서 한글이나 특수문자가 깨지지 않게 해줍니다.
output_path = '/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/data/processed/selected_tif_list.csv'
df_selected.to_csv(output_path, index=False, encoding='utf-8-sig')

print(f"\n✅ 최종 파일 리스트가 '{output_path}'로 저장되었습니다.")