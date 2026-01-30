"""
Actual implementation of the H3 unit analysis main pipeline.
"""

import sys
from pathlib import Path
import time

# 프로젝트 루트 설정
current_file = Path(__file__).resolve()
project_root = current_file.parents[4] 
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from utils.dk_gee_initialize import initialize_gee
initialize_gee()

import ee
import time
import numpy as np
import geopandas as gpd
from pathlib import Path
from h3_manager import H3Manager
from gee_aggregator import GEEAggregator

# Settings and file paths
ASSET_ID = 'projects/optimistic-keel-464104-j1/assets/Vietnam_Rice_Feature_Stack_Full_v1'
VN_GDF_PATH = '/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/data/processed/vietnam_provinces_cleaned.geojson'  # shapeName 컬럼이 포함된 파일
DRIVE_FOLDER = 'Vietnam_Rice_H3_Unit_Analysis'
H3_RESOLUTION = 6


def run_h3_aggregation_pipeline():
    # Create H3 GeoDataFrame using h3_manager
    print("Step One: 베트남 H3 그리드 생성 및 Province 매핑 시작...")

    # direct file and set resolution
    vn_boundary = gpd.read_file(VN_GDF_PATH)
    h3_m = H3Manager(resolution=H3_RESOLUTION)
    
    # 베트남 경계 내의 모든 H3 셀 생성 및 Province 정보 결합
    df_h3_all = h3_m.create_vietnam_h3_grid(vn_boundary)
    print(f"총 {len(df_h3_all)}개의 H3 셀이 포함된 GeoDataFrame이 생성되었습니다.")
    h3_m.save_h3_gdf(df_h3_all, 'data/processed/vietnam_h3_res6.geojson')

    # Caculate H3 cell unit satellite data statistics using GEE in batches (computational efficiency)
    # 20 batches
    num_batches = 20
    batch_indices = np.array_split(df_h3_all.index, num_batches)
    aggregator = GEEAggregator(ASSET_ID)
    tasks = []

    print(f"Step Two: {num_batches}개의 배치로 나누어 GEE 태스크를 생성합니다.")

    # Step Three: Create GEE tasks and collect statistics
    for i, indices in enumerate(batch_indices):
        batch_id = i + 1
        df_batch = df_h3_all.loc[indices]
        
        # GEE에서 집계 계산 수행
        final_fc_batch = aggregator.get_h3_stats_task(df_batch)
        
        # Export task to Google Drive
        task_name = f'VN_H3_Batch_{batch_id:02d}'
        task = ee.batch.Export.table.toDrive(
            collection=final_fc_batch,
            description=task_name,
            folder=DRIVE_FOLDER,
            fileFormat='CSV'
        )
        task.start()
        tasks.append(task)
        print(f"[Batch {batch_id:02d}] 태스크 등록 완료")

    # Step Four: Track task states
    print("\n🎧 모든 배치의 진행 상태를 모니터링합니다 (60초 간격)...")
    start_time = time.time()
    
    while any(t.active() for t in tasks):
        states = [t.status()['state'] for t in tasks]
        elapsed = (time.time() - start_time) / 60
        
        running = states.count('RUNNING')
        ready = states.count('READY')
        completed = states.count('COMPLETED')
        failed = states.count('FAILED')
        
        print(f"[{elapsed:.1f}분 경과] 완료:{completed} | 실행중:{running} | 대기:{ready} | 실패:{failed}   ", end='\r')
        time.sleep(60)

    print("\n" + "="*50)
    print(f"모든 H3 데이터 수집이 완료되었습니다! (총 소요 시간: {(time.time() - start_time)/60:.1f}분)")
    print(f"구글 드라이브 '{DRIVE_FOLDER}' 폴더에서 결과 파일들을 확인하세요.")
    print("="*50)

if __name__ == "__main__":
    run_h3_aggregation_pipeline()