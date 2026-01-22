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
from four_label_dataset import get_label_data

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

# Get feature stack and label data
feature_stack = get_my_feature_stack(roi)
label_dataset, class_proportions = get_label_data(roi)
combined_stack = feature_stack.addBands(label_dataset) 

# Sampling Parameters
TOTAL_POINTS = 20000
NUM_BATCHES = 100
points_per_batch = TOTAL_POINTS // NUM_BATCHES

class_values = list(class_proportions.keys()) # [0, 1, 2, 3]
class_points = [max(1, int(points_per_batch * prop)) for prop in class_proportions.values()]

print(f"설정된 배치당 클래스별 추출 개수: {dict(zip(class_values, class_points))}")
print(f"총 {NUM_BATCHES}개의 배치를 구글 드라이브로 전송하기 시작합니다.")

# collect satellite samples in batches and export to Google Drive
start_total = time.time()

for i in range(NUM_BATCHES):
    batch_start = time.time()
    batch_id = i + 1
    
    # 계층화 랜덤 샘플링 실행
    samples = combined_stack.stratifiedSample(
        numPoints=0, # classPoints를 직접 사용하므로 0 설정
        classBand='label',
        region=roi,
        scale=10, # Sentinel-2 해상도 기준
        seed=batch_id, # 각 배치마다 다른 시드값 부여
        classValues=class_values,
        classPoints=class_points,
        tileScale=16, # 연산 메모리 최적화
        geometries=True # 위경도 좌표 포함 (.geo 컬럼 생성)
    )

    # 구글 드라이브로 내보내기 Task 생성
    task_name = f"VN_Rice_Batch_{batch_id:03d}"
    task = ee.batch.Export.table.toDrive(
        collection=samples,
        description=task_name,
        fileNamePrefix=task_name,
        fileFormat='CSV'
    )
    
    # GEE 서버에 작업 요청
    task.start()
    
    batch_elapsed = time.time() - batch_start
    print(f"✅ [{batch_id:03d}/100] '{task_name}' 제출 완료 ({batch_elapsed:.2f}초)")

print(f"\n🎉 모든 배치 제출 완료! 총 소요 시간: {time.time() - start_total:.2f}초")
print("💡 GEE 'Tasks' 탭 혹은 구글 드라이브에서 파일 생성을 확인하세요.")