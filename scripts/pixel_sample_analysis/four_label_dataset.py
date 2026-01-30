import sys
import os
import ee
import geemap
import time
from pathlib import Path

import os
import numpy as np
import sys
from pathlib import Path

current_file = Path(__file__).resolve()
project_root = current_file.parents[3] # 상위로 두 단계 이동 (폴더 구조에 맞춰 숫자 조절)

# 프로젝트 루트와 utils가 포함된 경로를 sys.path 맨 앞에 추가
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# upload data and loaders
from utils.boundaries import VietnamBoundaryLoader
from utils.dk_gee_initialize import initialize_gee
from one_define_feature_stack import get_my_feature_stack

# Initialize GEE
initialize_gee()

# define roi
loader = VietnamBoundaryLoader()
vietnam_gdf = loader.get_boundary()
vietnam_ee = geemap.gdf_to_ee(vietnam_gdf)
roi = vietnam_ee.geometry()

# define file paths
DEFINED_PROJECT_ID = 'optimistic-keel-464104-j1'
DEFINED_FOLDER_PATH = f'projects/{DEFINED_PROJECT_ID}/assets/vietnam_rice'
label_col = ee.ImageCollection(DEFINED_FOLDER_PATH)

def get_label_data(roi):
    """
    라벨 데이터셋을 로드하고, 베트남 전체 영역에 대한 클래스 분포 비율을 계산하여 반환합니다.
    """
    PROJECT_ID = DEFINED_PROJECT_ID
    FOLDER_PATH = DEFINED_FOLDER_PATH
    
    # 1. 라벨 컬렉션 로드 및 모자이크
    label_col = ee.ImageCollection(FOLDER_PATH)
    label_dataset = label_col.mosaic().clip(roi).rename('label').uint8()

    # 제대로 불러와졌는지 확인 (이미지 개수 출력)
    print(f"컬렉션 내 이미지 개수: {label_col.size().getInfo()}")
    
    # 2. 서버 사이드 히스토그램 계산
    print("베트남 전체 영역의 클래스 분포 비율을 계산 중...")
    stats = label_dataset.reduceRegion(
        reducer=ee.Reducer.frequencyHistogram(),
        geometry=roi,
        scale=100, 
        maxPixels=1e13
    ).get('label').getInfo()

    total_pixels = sum(stats.values())
    # 클래스별 실제 면적 비율 산출
    class_proportions = {int(k): v / total_pixels for k, v in stats.items()}
    
    return label_dataset, class_proportions


# 이 파일이 직접 실행될 때만 시각화를 수행하도록 설정
if __name__ == "__main__":
    # GEE 초기화
    initialize_gee()
    
    # ROI 로드
    loader = VietnamBoundaryLoader()
    vietnam_gdf = loader.get_boundary()
    vietnam_ee = geemap.gdf_to_ee(vietnam_gdf)
    roi = vietnam_ee.geometry()
    
    # 함수 호출
    label_img, proportions = get_label_data(roi)
    
    print("계산된 클래스 비율:")
    for cls, prop in proportions.items():
        print(f"   - Class {cls}: {prop*100:.2f}%")

    # 시각화: 1. 지도 객체 생성 및 중심 설정
    Map = geemap.Map()
    Map.centerObject(vietnam_ee, 6) # 베트남이 한눈에 들어오도록 줌 레벨 6 설정

    # 2. 라벨 시각화 설정 (0: 흰색, 1: 연두, 2: 초록, 3: 진초록)
    # 0: 노랑 (비재배/기타), 1: 초록 (단모작), 2: 진초록 (이모작), 3: 빨강 (삼모작 이상)
    label_vis = {
        'min': 0, 
        'max': 3, 
        'palette': [
            '#FFFF00', # 0: Yellow (비재배/기타)
            '#00FF00', # 1: Bright Green (단모작)
            '#006400',  # 2: Dark Green (이모작)
            '#FF0000', # 3: Red (삼모작 이상)
        ]
    }
    # 3. 레이어 추가
    # 베트남 국경선 (빨간색 실선)
    Map.addLayer(vietnam_ee.style(color='red', fillColor='00000000'), {}, 'Vietnam Boundary')

    # 벼 재배 라벨 데이터
    Map.addLayer(label_img, label_vis, 'Vietnam Rice Intensity (GT)')

    # 4. 지도 저장 및 표시
    save_path = "/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/results/html/vietnam_label_check.html"
    Map.save(save_path)

    print(f"시각화 완료! '{save_path}' 파일을 브라우저에서 열어보세요.")
