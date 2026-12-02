import streamlit as st
import pandas as pd
import numpy as np

# ページ設定
st.set_page_config(page_title="JRA予想分析支援ツール", layout="wide")
st.title("🏇 JRA予想分析ダッシュボード")

# キャッシュ機能を使ってCSVを高速読み込み
@st.cache_data
def load_data():
    df = pd.read_csv("JRA_予想分析_軽量版.csv", encoding="utf-8-sig")
    
    # ★追加：完全に重複している行をここで自動的に1つにまとめる（削除する）
    df = df.drop_duplicates()
    
    # 数値計算のためにデータ型を変換
    df['着順_数値'] = pd.to_numeric(df['着順_数値'], errors='coerce')
    df['人気'] = pd.to_numeric(df['人気'], errors='coerce')
    df['馬番'] = pd.to_numeric(df['馬番'], errors='coerce')
    df['枠番'] = pd.to_numeric(df['枠番'], errors='coerce')
    
    # 払戻金関連の列を数値化（カンマを除去）
    payout_cols = ['単勝払戻', '複勝払戻', '馬連払戻', 'ワイド払戻', '3連複払戻', '3連単払戻']
    for col in payout_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col].astype(str).str.replace(',', ''), errors='coerce')
            
    return df

df = load_data()

# ==========================================
# サイドバー：検索条件フィルタ
# ==========================================
st.sidebar.header("🔍 絞り込み条件")
st.sidebar.markdown("※指定しない場合は全データが対象になります")

tracks = sorted(df['競馬場'].dropna().unique())
surfaces = sorted(df['芝・ダート'].dropna().unique())
distances = sorted(df['距離(m)'].dropna().unique())
conditions = sorted(df['馬場状態'].dropna().unique())

sel_tracks = st.sidebar.multiselect("競馬場", tracks)
sel_surfaces = st.sidebar.multiselect("芝・ダート", surfaces)
sel_distances = st.sidebar.multiselect("距離(m)", distances)
sel_conditions = st.sidebar.multiselect("馬場状態", conditions)

# データのフィルタリング処理
df_filtered = df.copy()
if sel_tracks: df_filtered = df_filtered[df_filtered['競馬場'].isin(sel_tracks)]
if sel_surfaces: df_filtered = df_filtered[df_filtered['芝・ダート'].isin(sel_surfaces)]
if sel_distances: df_filtered = df_filtered[df_filtered['距離(m)'].isin(sel_distances)]
if sel_conditions: df_filtered = df_filtered[df_filtered['馬場状態'].isin(sel_conditions)]

st.sidebar.write(f"📊 対象データ件数: {len(df_filtered)} 行")

# ==========================================
# 共通関数：成績と回収率の計算、および色付け（ヒートマップ）
# ==========================================
def calc_stats_and_style(data, group_col):
    if data.empty:
        return None
        
    data = data.copy()
    
    # 払戻計算用：自分が1着の時だけ単勝払戻を、3着以内の時だけ複勝払戻を取得
    data['実_単勝払戻'] = np.where(data['着順_数値'] == 1, data['単勝払戻'], 0)
    data['実_複勝払戻'] = np.where(data['着順_数値'] <= 3, data['複勝払戻'], 0)
    
    # 基本成績と払戻合計を計算
    stats = data.groupby(group_col).agg(
        出走回数=('着順_数値', 'count'),
        一着=('着順_数値', lambda x: (x == 1).sum()),
        連対=('着順_数値', lambda x: (x <= 2).sum()),
        三着内=('着順_数値', lambda x: (x <= 3).sum()),
        単勝回収計=('実_単勝払戻', 'sum'),
        複勝回収計=('実_複勝払戻', 'sum')
    ).reset_index()
    
    # 確率を計算
    stats['勝率(%)'] = (stats['一着'] / stats['出走回数'] * 100).round(1)
    stats['連対率(%)'] = (stats['連対'] / stats['出走回数'] * 100).round(1)
    stats['複勝率(%)'] = (stats['三着内'] / stats['出走回数'] * 100).round(1)
    
    # 回収率を計算: (払戻計 / (出走回数 * 100円)) * 100
    stats['単勝回収率(%)'] = (stats['単勝回収計'] / stats['出走回数']).round(1)
    stats['複勝回収率(%)'] = (stats['複勝回収計'] / stats['出走回数']).round(1)
    
    # 不要な列を削除してインデックス設定
    stats = stats.drop(columns=['単勝回収計', '複勝回収計']).sort_values(group_col).set_index(group_col)
    
    # --- Pandas Stylerを使ったヒートマップ設定 ---
    styled_df = stats.style.format(precision=1)\
        .background_gradient(
            cmap='coolwarm', 
            subset=['単勝回収率(%)', '複勝回収率(%)'], 
            vmin=50, vmax=150
        )\
        .background_gradient(
            cmap='Greens', 
            subset=['勝率(%)', '連対率(%)', '複勝率(%)']
        )
    return styled_df

# ==========================================
# メイン画面：4つのタブ
# ==========================================
tab1, tab2, tab3, tab4 = st.tabs([
    "👑 1. 人気別確率・回収率", 
    "🔢 2. 馬番別確率・回収率", 
    "🚪 3. 枠番(内外)傾向", 
    "💰 4. 馬券配当傾向"
])

with tab1:
    st.subheader("人気順による成績・回収率（ヒートマップ）")
    st.markdown("回収率が100%を超える（＝期待値がプラス）のゾーンが**<span style='color:red'>赤く</span>**光ります。", unsafe_allow_html=True)
    styled_ninki = calc_stats_and_style(df_filtered, '人気')
    if styled_ninki is not None:
        st.dataframe(styled_ninki, use_container_width=True)
    else:
        st.warning("条件に一致するデータがありません。")

with tab2:
    st.subheader("馬番（コース）別の成績・回収率（ヒートマップ）")
    styled_umaban = calc_stats_and_style(df_filtered, '馬番')
    if styled_umaban is not None:
        st.dataframe(styled_umaban, use_container_width=True)

with tab3:
    st.subheader("枠番による内外の有利不利と回収率")
    styled_wakuban = calc_stats_and_style(df_filtered, '枠番')
    
    if styled_wakuban is not None:
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("##### 枠番別の詳細成績")
            st.dataframe(styled_wakuban, use_container_width=True)
        
        with col2:
            st.markdown("##### 内枠(1〜4枠) vs 外枠(5〜8枠) の比較")
            df_inout = df_filtered.copy()
            df_inout['内外'] = df_inout['枠番'].apply(
                lambda x: '1_内枠 (1〜4枠)' if 1 <= x <= 4 else ('2_外枠 (5〜8枠)' if 5 <= x <= 8 else '不明')
            )
            styled_inout = calc_stats_and_style(df_inout[df_inout['内外'] != '不明'], '内外')
            st.dataframe(styled_inout, use_container_width=True)

with tab4:
    st.subheader("馬券種別の配当傾向・万馬券確率")
    if not df_filtered.empty:
        df_races = df_filtered.drop_duplicates(subset=['日付', '競馬場', 'R'])
        
        target_tickets = ['単勝払戻', '複勝払戻', '馬連払戻', 'ワイド払戻', '3連複払戻', '3連単払戻']
        payout_data = []
        
        for ticket in target_tickets:
            if ticket in df_races.columns:
                series = df_races[ticket].dropna()
                if len(series) > 0:
                    avg_payout = int(series.mean())
                    med_payout = int(series.median())
                    max_payout = int(series.max())
                    manbaken_rate = (series >= 10000).sum() / len(series) * 100
                    
                    payout_data.append({
                        "馬券種": ticket.replace('払戻', ''),
                        "平均配当(円)": f"¥{avg_payout:,}",
                        "中央値配当(円)": f"¥{med_payout:,}",
                        "最高配当(円)": f"¥{max_payout:,}",
                        "万馬券発生率": f"{manbaken_rate:.1f}%"
                    })
        
        if payout_data:
            st.table(pd.DataFrame(payout_data).set_index("馬券種"))