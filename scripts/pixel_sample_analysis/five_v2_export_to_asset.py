import sys
from pathlib import Path
import time

# 프로젝트 루트 설정
current_file = Path(__file__).resolve()
project_root = current_file.parents[3] 
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import ee
import geemap
from utils.boundaries import VietnamBoundaryLoader
from utils.dk_gee_initialize import initialize_gee
from one_define_feature_stack import get_my_feature_stack
from four_label_dataset import get_label_data

def export_feature_stack_to_asset():
    """
    72개 밴드(Feature) + 1개 밴드(Label)을 결합하여
    GEE Asset으로 저장하는 작업을 실행합니다.
    """
    # 1. GEE 초기화
    initialize_gee()
    
    # 2. ROI(베트남 전체) 로드
    loader = VietnamBoundaryLoader()
    vietnam_gdf = loader.get_boundary()
    vietnam_ee = geemap.gdf_to_ee(vietnam_gdf)
    roi = vietnam_ee.geometry()

    # # 메콩 델타 인근의 약 10km x 10km 영역 예시입니다.
    # test_roi = ee.Geometry.Rectangle([105.0, 10.0, 105.1, 10.1])
    # roi = test_roi
    
    print("ROI 설정 완료. Feature Stack 계산을 시작합니다...")

    # 3. 데이터 준비 (Feature Stack + Label)
    # : 이 과정은 "연산 정의"일 뿐 실제 계산은 Export 때 일어납니다.
    feature_stack = get_my_feature_stack(roi) # 72 Bands
    label_dataset, _ = get_label_data(roi)    # 1 Band ('label')
    
    # 4. 밴드 결합 (총 73 밴드)
    combined_stack = feature_stack.addBands(label_dataset)
    
    # 데이터 타입 최적화 (Float32로 통일하여 용량 절약)
    combined_stack = combined_stack.toFloat()
    
    # 5. Asset Export 설정
    # 주의: 사용자의 Cloud Project ID에 맞춰 경로를 수정해야 합니다.
    # 예: projects/your-project-id/assets/your-asset-name
    PROJECT_ID = 'optimistic-keel-464104-j1' 
    ASSET_ID = f'projects/{PROJECT_ID}/assets/Vietnam_Rice_Feature_Stack_Full_v1'
    
    description = 'Export_Vietnam_Rice_Stack_Full_v1'
    
    print(f"Asset ID 타겟: {ASSET_ID}")
    print("Export Task를 생성하고 시작합니다...")

    task = ee.batch.Export.image.toAsset(
        image=combined_stack,
        description=description,
        assetId=ASSET_ID,
        region=roi,
        scale=10,        # Sentinel-2 해상도
        maxPixels=1e13,  # 대용량 허용
        crs='EPSG:4326'  # WGS84
    )
    
    # 6. 작업 시작
    task.start()
    print(f"✅ 작업 시작됨! Task ID: {task.id}")

    # ==========================================
    # ⏱️ 실시간 진행 시간 확인 루프
    # ==========================================
    start_time = time.time() # 시작 시각 기록

    print("\n⌛ 서버에서 연산 중... (이 작업은 몇 시간이 걸릴 수 있습니다.)")
    print("상태 업데이트는 1분마다 표시됩니다.")
    
    while task.active(): # 태스크가 실행 중(READY/RUNNING)인 동안 반복
        elapsed_min = (time.time() - start_time) / 60
        status = task.status() # 현재 상태 가져오기
        
        # 'state'는 READY, RUNNING, COMPLETED, FAILED 중 하나
        current_state = status.get('state', 'UNKNOWN')
        
        print(f"🕒 경과 시간: {elapsed_min:.1f}분 | 현재 상태: {current_state}")
        
        # 서버 부하를 줄이기 위해 60초 간격으로 체크
        time.sleep(60)

    # 루프 종료 후 최종 결과 확인
    final_status = task.status()
    total_time = (time.time() - start_time) / 60

    if final_status['state'] == 'COMPLETED':
        print(f"\n🎉 완료! 총 소요 시간: {total_time:.1f}분")
        print(f"Asset 생성 위치: {ASSET_ID}")
    else:
        print(f"\n❌ 작업 실패 또는 중단됨. 최종 상태: {final_status['state']}")
        print(f"에러 메시지: {final_status.get('error_message', '없음')}")

if __name__ == "__main__":
    export_feature_stack_to_asset()
