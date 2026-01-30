import rasterio
import os
import numpy as np
import sys
from pathlib import Path

current_file = Path(__file__).resolve()
project_root = current_file.parents[3] # 상위로 두 단계 이동 (폴더 구조에 맞춰 숫자 조절)

# 2. 프로젝트 루트와 utils가 포함된 경로를 sys.path 맨 앞에 추가
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

# 1. 파일 경로 설정
tif_dir = "/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/data/raw/GEE_SEA_Rice_Ci10_20250110"

import rasterio
import os
import pandas as pd
from tqdm import tqdm # 진행률 표시를 위해 추가

def get_tif_metadata(tif_dir):
    metadata_list = []
    
    # 폴더 내 모든 .tif 파일 리스트업
    tif_files = [f for f in os.listdir(tif_dir) if f.endswith('.tif')]
    
    print(f"📂 총 {len(tif_files)}개의 파일을 분석합니다...")

    for file_name in tqdm(tif_files):
        file_path = os.path.join(tif_dir, file_name)
        
        try:
            with rasterio.open(file_path) as src:
                # 데이터 값 확인을 위해 첫 번째 밴드 읽기 (Unique 값 추출)
                data = src.read(1)
                unique_vals = sorted(np.unique(data).tolist())
                
                # 메타데이터 수집
                meta = {
                    '파일명': file_name,
                    '가로(Width)': src.width,
                    '세로(Height)': src.height,
                    '밴드개수': src.count,
                    '데이터타입(Dtype)': src.dtypes[0],
                    '좌표계(CRS)': str(src.crs),
                    '해상도(Scale_X)': round(src.transform[0], 8),
                    '해상도(Scale_Y)': round(src.transform[4], 8),
                    '최솟값': data.min(),
                    '최댓값': data.max(),
                    '고유값(Labels)': unique_vals,
                    '용량(MB)': round(os.path.getsize(file_path) / (1024 * 1024), 2)
                }
                metadata_list.append(meta)
        except Exception as e:
            print(f"❌ {file_name} 분석 중 오류 발생: {e}")

    # 데이터프레임 생성
    df = pd.DataFrame(metadata_list)
    return df

# 실행 부분
import numpy as np
tif_dir = '/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/data/raw/GEE_SEA_Rice_Ci10_20250110'
df_metadata = get_tif_metadata(tif_dir)

# 결과 출력
print("\n--- [전체 파일 메타데이터 정리] ---")
df_metadata.to_csv('tif_metadata_summary.csv', index=False, encoding='utf-8-sig')

