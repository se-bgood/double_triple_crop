import ee
import geemap
import os
import sys
from pathlib import Path

# 1. 프로젝트 루트 설정
current_file = Path(__file__).resolve()
project_root = current_file.parents[4]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from utils.dk_gee_initialize import initialize_gee
initialize_gee()

from geemap import foliumap
from branca.element import Template, MacroElement


def add_discrete_legend(fmap, title, items, position="bottomright"):
    pos_css = {
        "bottomright": "bottom: 20px; right: 20px;",
        "bottomleft": "bottom: 20px; left: 20px;",
        "topright": "top: 20px; right: 20px;",
        "topleft": "top: 20px; left: 20px;",
    }[position]

    rows = "\n".join(
        f"""
        <div style="display:flex; align-items:center; margin:4px 0;">
          <div style="width:14px; height:14px; background:{color}; border:1px solid #333; margin-right:8px;"></div>
          <div style="font-size:13px;">{label}</div>
        </div>
        """
        for label, color in items
    )

    template = f"""
    {{% macro html(this, kwargs) %}}
    <div style="
        position: fixed;
        z-index: 9999;
        {pos_css}
        background: rgba(255,255,255,0.95);
        padding: 10px 12px;
        border: 1px solid rgba(0,0,0,0.2);
        border-radius: 8px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.15);
        max-width: 220px;">
      <div style="font-weight: 600; margin-bottom: 6px; font-size: 14px;">{title}</div>
      {rows}
    </div>
    {{% endmacro %}}
    """
    macro = MacroElement()
    macro._template = Template(template)
    fmap.get_root().add_child(macro)


def add_gradient_colorbar(
    fmap,
    title,
    vmin,
    vmax,
    colors,
    position="bottomleft",
    offset_px=0,
):
    """
    offset_px:
      - bottom positions: positive -> move UP, negative -> move DOWN
      - top positions:    positive -> move DOWN, negative -> move UP
    """
    base = 20
    if position == "bottomleft":
        pos_css = f"bottom: {base + offset_px}px; left: 20px;"
    elif position == "bottomright":
        pos_css = f"bottom: {base + offset_px}px; right: 20px;"
    elif position == "topleft":
        pos_css = f"top: {base + offset_px}px; left: 20px;"
    elif position == "topright":
        pos_css = f"top: {base + offset_px}px; right: 20px;"
    else:
        raise ValueError("position must be one of: bottomleft, bottomright, topleft, topright")

    grad = ", ".join(colors)

    template = f"""
    {{% macro html(this, kwargs) %}}
    <div style="
        position: fixed;
        z-index: 9999;
        {pos_css}
        background: rgba(255,255,255,0.95);
        padding: 10px 12px;
        border: 1px solid rgba(0,0,0,0.2);
        border-radius: 8px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.15);
        width: 240px;">
      <div style="font-weight: 600; margin-bottom: 6px; font-size: 14px;">{title}</div>
      <div style="height: 12px; border-radius: 6px; border:1px solid #333;
                  background: linear-gradient(to right, {grad});"></div>
      <div style="display:flex; justify-content:space-between; font-size:12px; margin-top:6px;">
        <span>{vmin}</span><span>{vmax}</span>
      </div>
    </div>
    {{% endmacro %}}
    """
    macro = MacroElement()
    macro._template = Template(template)
    fmap.get_root().add_child(macro)


def check_html_all_layers():
    initialize_gee()

    PROJECT_ID = "optimistic-keel-464104-j1"
    ASSET_ID = f"projects/{PROJECT_ID}/assets/Vietnam_Rice_Feature_Stack_Full_v1"
    output_html = "/home/user/workspace/satellite-analysis/worktrees/double_triple_crop/results/html/vietnam_satellite_check_2020_final_v3.html"
    os.makedirs(os.path.dirname(output_html), exist_ok=True)

    try:
        saved_stack = ee.Image(ASSET_ID)
        band_names = saved_stack.bandNames().getInfo()

        # ✅ folium 기반 맵 (정적 HTML에 안정적)
        Map = foliumap.Map()
        Map.centerObject(saved_stack, 6)

        # add google satellite basemap
        Map.add_basemap('HYBRID')

        # 팔레트
        ndvi_palette = ["#FFFFFF", "#F4D03F", "#27AE60", "#186A3B"]
        vh_palette = ["#000000", "#444444", "#888888", "#FFFFFF"]

        # Rice intensity legend items
        legend_items = [
            ("0: Non-Rice", "#FFFFFF"), # white for Non-Rice
            ("1: Single",   "#E67E22"),
            ("2: Double",   "#2ECC71"),
            ("3: Triple",   "#8E44AD"),
        ]

        # Label band
        label_band = "label" if "label" in band_names else (band_names[-1] if band_names else None)
        if label_band:
            Map.addLayer(
                saved_stack.select(label_band),
                {"min": 0, "max": 3, "palette": [c for _, c in legend_items]},
                "Rice Intensity",
                True,
                0.5,
            )

        # NDVI & VH 12개월
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        for i, month in enumerate(months):
            ndvi_band = f"NDVI_{i}"
            if ndvi_band in band_names:
                Map.addLayer(
                    saved_stack.select(ndvi_band),
                    {"min": 0, "max": 1, "palette": ndvi_palette},
                    f"NDVI {month}",
                )

            vh_band = f"VH_{i}"
            if vh_band in band_names:
                Map.addLayer(
                    saved_stack.select(vh_band),
                    {"min": -35, "max": -5, "palette": vh_palette},
                    f"VH Radar {month}",
                )

        # ✅ 레이어 체크박스 UI 복구
        Map.addLayerControl()

        # ✅ (요청) 왼쪽 아래: NDVI가 위 / VH가 아래 (세로 스택)
        # bottomleft 기준:
        # - offset_px가 클수록 "위로" 올라감
        # - offset_px가 작을수록(음수) "아래로" 내려감
        add_gradient_colorbar(
            Map,
            title="NDVI",
            vmin=0,
            vmax=1,
            colors=ndvi_palette,
            position="bottomleft",
            offset_px=95,   # 👈 위쪽(=NDVI)
        )
        add_gradient_colorbar(
            Map,
            title="VH (dB)",
            vmin=-35,
            vmax=-5,
            colors=vh_palette,
            position="bottomleft",
            offset_px=0,    # 👈 아래쪽(=VH)
        )

        # Rice Intensity legend (오른쪽 아래)
        add_discrete_legend(Map, title="Rice Intensity", items=legend_items, position="bottomright")

        # 저장
        Map.save(output_html)
        print(f"✅ HTML 생성 완료! 확인: {output_html}")

    except Exception as e:
        print(f"❌ 오류 발생: {e}")


if __name__ == "__main__":
    check_html_all_layers()
