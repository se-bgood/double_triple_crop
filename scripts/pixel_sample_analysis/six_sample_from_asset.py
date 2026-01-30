import sys
from pathlib import Path
import time

# 프로젝트 루트 설정
current_file = Path(__file__).resolve()
project_root = current_file.parents[4] 
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import ee
import geemap
from utils.boundaries import VietnamBoundaryLoader
from utils.dk_gee_initialize import initialize_gee

# 설정
PROJECT_ID = 'optimistic-keel-464104-j1'
ASSET_ID = f'projects/{PROJECT_ID}/assets/Vietnam_Rice_Feature_Stack_Full_v1'
DRIVE_FOLDER = 'GEE_Vietnam_Rice_Pixel_Samples'


def sample_from_asset_simple():
    initialize_gee()
    
    # 1. Asset 로드
    print(f" Asset 로딩 중: {ASSET_ID}")
    combined_image = ee.Image(ASSET_ID)
    combined_image = ee.Image(ASSET_ID).cast({'label': 'int32'})
    sat_mask = combined_image.select('NDVI_0').mask()
    
    # 2. ROI 설정: 별도의 로더 없이 Asset 이미지의 경계를 그대로 사용
    roi = combined_image.geometry()
    
    # 3. 클래스별 픽셀 수(비율) 계산
    # scale=1000(1km)으로 설정하여 전역 연산 부하를 최소화
    print("📊 클래스 비율 분석 중 (Asset 자체 경계 사용)...")
    stats = combined_image.select('label').updateMask(sat_mask).reduceRegion(
        reducer=ee.Reducer.frequencyHistogram(),
        geometry=roi,
        scale=10, 
        maxPixels=1e13
    ).get('label').getInfo()
    
    total_pixels = sum(stats.values())
    class_proportions = {int(float(k)): v / total_pixels for k, v in stats.items()}
    
    print("✅ 계산된 클래스 비율:")
    for cls, prop in class_proportions.items():
        print(f"   - Class {cls}: {prop*100:.2f}%")
    
    

    # 4. 샘플링 파라미터
    TOTAL_POINTS = 20000
    NUM_BATCHES = 20 
    points_per_batch = TOTAL_POINTS // NUM_BATCHES
    
    class_values = list(class_proportions.keys())
    class_points = [max(1, int(points_per_batch * prop)) for prop in class_proportions.values()]

    # 5. Export 작업 제출
    tasks = []
    print(f"\n🚀 {NUM_BATCHES}개 배치 작업 제출 시작...")
    for i in range(NUM_BATCHES):
        batch_id = i + 1
        samples = combined_image.updateMask(sat_mask).stratifiedSample(
            numPoints=0,
            classBand='label',
            region=roi,
            scale=10, # 실제 샘플 추출은 10m 정밀도로 수행
            seed=batch_id,
            classValues=class_values,
            classPoints=class_points,
            tileScale=4,
            geometries=True
        )
        
        task_name = f"VN_Rice_AssetSample_Batch_{batch_id:02d}"
        task = ee.batch.Export.table.toDrive(
            collection=samples,
            description=task_name,
            fileNamePrefix=task_name,
            folder=DRIVE_FOLDER,
            fileFormat='CSV'
        )
        task.start()
        tasks.append(task)
        print(f"\r   제출 중: {batch_id}/{NUM_BATCHES}", end="")

    # 6. 실시간 진행률 모니터링
    print("\n\n" + "="*50)
    start_time = time.time()
    while True:
        status_counts = {'READY': 0, 'RUNNING': 0, 'COMPLETED': 0, 'FAILED': 0}
        for t in tasks:
            s = t.status()['state']
            if s in status_counts: status_counts[s] += 1
            elif s in ['CANCELLED', 'CANCEL_REQUESTED']: status_counts['FAILED'] += 1
        
        comp = status_counts['COMPLETED']
        pct = (comp / NUM_BATCHES) * 100
        bar = '█' * int(pct/5) + '-' * (20 - int(pct/5))
        elap = (time.time() - start_time) / 60
        
        print(f"\r|{bar}| {pct:3.0f}% ({comp}/{NUM_BATCHES}) | {elap:.1f}분 | 🏃 {status_counts['RUNNING']} | ⏳ {status_counts['READY']}", end="")
        
        if comp + status_counts['FAILED'] == NUM_BATCHES:
            print(f"\n\n🎉 작업 종료! 총 소요 시간: {elap:.1f}분")
            break
        time.sleep(30)

if __name__ == "__main__":
    sample_from_asset_simple()