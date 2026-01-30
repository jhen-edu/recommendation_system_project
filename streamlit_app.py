import streamlit as st
import pandas as pd
import numpy as np
import json  # Added for json.loads
import os
import networkx as nx
from sklearn.metrics.pairwise import cosine_similarity
import plotly.express as px
import ast  # Crucially, import ast for literal_eval


# --- Utility Functions --- #
def normalize_kp(kp_dict):
    label = str(kp_dict.get("label", "")).strip()
    desc = str(kp_dict.get("desc", "")).strip()
    return label, desc


def get_video_tags(row, tag_name_map):
    if not isinstance(row["kp_predicted"], list):
        return []
    tag_codes = [x["pred_tag"] for x in row["kp_predicted"] if x and "pred_tag" in x]
    tag_names = [tag_name_map.get(c, c) for c in tag_codes]
    return list(set(tag_names))


def build_kp_embedding_map(df, kp_vectors, kp_index_map):
    kp_map = {}
    for r_idx, row in df.iterrows():
        if not isinstance(row["knowledge_points"], list):
            for k_idx in range(5):  # Assuming 5 knowledge points per video, fill with zeros
                kp_map[(r_idx, k_idx)] = np.zeros(kp_vectors.shape[1])
            continue

        for k_idx, kp_dict in enumerate(row["knowledge_points"]):
            if kp_dict is None:
                kp_map[(r_idx, k_idx)] = np.zeros(kp_vectors.shape[1])
                continue

            kp_label = kp_dict.get("label", "")
            if kp_label and kp_label in kp_index_map:
                vector_idx = kp_index_map[kp_label]
                emb = kp_vectors[vector_idx]
                if isinstance(emb, list):  # Ensure emb is a numpy array
                    kp_map[(r_idx, k_idx)] = np.array(emb)
                else:
                    kp_map[(r_idx, k_idx)] = emb
            else:
                kp_map[(r_idx, k_idx)] = np.zeros(kp_vectors.shape[1])
    return kp_map


def collect_kp_index_and_tag_for_row(df, row_index):
    pairs = []
    if isinstance(df.loc[row_index, "kp_predicted"], list):
        for k_idx, kp_info in enumerate(df.loc[row_index, "kp_predicted"]):
            if kp_info and isinstance(kp_info, dict) and "pred_tag" in kp_info:
                tag_code = kp_info["pred_tag"]
                pairs.append(((row_index, k_idx), tag_code))
    return pairs


def compute_kp_similarity_score(df, row_A_idx, row_B_idx, kp_embedding_map):
    pairs_A = collect_kp_index_and_tag_for_row(df, row_A_idx)
    pairs_B = collect_kp_index_and_tag_for_row(df, row_B_idx)

    tags_A_all = {tag for (_, tag) in pairs_A}
    tags_B_all = {tag for (_, tag) in pairs_B}

    shared_tags = tags_A_all.intersection(tags_B_all)
    if not shared_tags:
        return 0.0

    sims = []
    for tag in shared_tags:
        A_kp_indices_for_tag = [idx for (idx, t) in pairs_A if t == tag]
        B_kp_indices_for_tag = [idx for (idx, t) in pairs_B if t == tag]

        for a_kp_idx in A_kp_indices_for_tag:
            for b_kp_idx in B_kp_indices_for_tag:
                embA = kp_embedding_map[a_kp_idx]
                embB = kp_embedding_map[b_kp_idx]
                sims.append(float(cosine_similarity(embA.reshape(1, -1), embB.reshape(1, -1))[0][0]))

    if not sims:
        return 0.0

    mean_sim = float(np.mean(sims))

    all_unique_tags_count_A = len(tags_A_all)
    if all_unique_tags_count_A == 0:
        return 0.0

    scaling_factor = len(shared_tags) / all_unique_tags_count_A

    return mean_sim * scaling_factor


# --- Recommendation Functions (as provided in notebook) --- #
def normalize_layer(layer):
    if not layer:
        return {}
    vals = np.array(list(layer.values()))
    min_v, max_v = vals.min(), vals.max()
    if (max_v - min_v) == 0:
        return {k: 0.0 for k in layer.keys()}  # Or 1.0 if we assume perfect match
    return {k: (v - min_v) / (max_v - min_v) for k, v in layer.items()}


def recommend_hybrid_v1(video_id: str, G_full, df, video_vectors, top_k: int = 5, w_sem=0.45, w_kp=0.35, w_topic=0.20, alpha_kp=0.7):

    vid_node = f"VID::{video_id}"
    if vid_node not in G_full:
        candidates = [n for n in G_full.nodes if n.startswith("VID::") and video_id in n]
        if candidates:
            vid_node = candidates[0]
        else:
            st.warning(f"找不到節點 {vid_node}")
            return pd.DataFrame()

    vid_index = df.index[df["filename"] == video_id].tolist()
    if not vid_index:
        st.warning(f"找不到影片 {video_id} 的索引")
        return pd.DataFrame()
    vid_index = vid_index[0]

    # 1. 語意層
    sims = cosine_similarity([video_vectors[vid_index]], video_vectors)[0]
    sem_layer = {}
    for i, s in enumerate(sims):
        other_vid = df.iloc[i]["filename"]
        if other_vid != video_id:
            sem_layer[f"VID::{other_vid}"] = s

    # 2. 知識點層
    kp_layer = {}
    kp_nodes = [nbr for nbr in G_full.neighbors(vid_node) if nbr.startswith("KP::")]

    for kp in kp_nodes:
        connected_vids = [nbr for nbr in G_full.neighbors(kp) if nbr.startswith("VID::")]
        for nbr in connected_vids:
            if nbr != vid_node:
                kp_layer[nbr] = kp_layer.get(nbr, 0) + (alpha_kp / len(connected_vids))

        for sim_kp in list(G_full[kp].keys()):  # Use list() to iterate over a copy of keys
            if sim_kp.startswith("KP::"):
                if G_full.has_edge(kp, sim_kp):
                    attrs = G_full.get_edge_data(kp, sim_kp)
                    sim_w = attrs.get("weight", 0)
                    connected_vids = [nbr for nbr in G_full.neighbors(sim_kp) if nbr.startswith("VID::")]
                    if connected_vids:  # Avoid division by zero
                        for nbr in connected_vids:
                            if nbr != vid_node:
                                kp_layer[nbr] = kp_layer.get(nbr, 0) + ((1 - alpha_kp) * sim_w / len(connected_vids))

    # 3. 主題層
    topic_layer = {}
    topic_id = G_full.nodes[vid_node].get("topic_id")
    if topic_id is not None:
        for node, data in G_full.nodes(data=True):
            if node.startswith("VID::") and node != vid_node and data.get("topic_id") == topic_id:
                sim_val = sem_layer.get(node, 0)
                topic_layer[node] = w_topic * (0.5 + sim_val / 2)

    # 4. 合併與正規化
    all_nodes = set(sem_layer.keys()) | set(kp_layer.keys()) | set(topic_layer.keys())
    total_scores = {}

    sem_norm = normalize_layer(sem_layer)
    kp_norm = normalize_layer(kp_layer)
    topic_norm = normalize_layer(topic_layer)

    for n in all_nodes:
        total_scores[n] = w_sem * sem_norm.get(n, 0) + w_kp * kp_norm.get(n, 0) + w_topic * topic_norm.get(n, 0)

    # 5. 結果整理
    recs = sorted(total_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    results = []
    for v, score in recs:
        v_clean = v.replace("VID::", "")
        topic_label = df.loc[df["filename"] == v_clean, "video_topic_label_reduced"].iloc[0]
        results.append(
            {
                "video": v_clean,
                "semantic": round(sem_norm.get(v, 0), 3),
                "knowledge": round(kp_norm.get(v, 0), 3),
                "topic": round(topic_norm.get(v, 0), 3),
                "score": round(score, 3),
                "topic_label": topic_label,
            }
        )

    return pd.DataFrame(results)


def recommend_hybrid_v2(
    video_id,
    df,
    video_vectors,
    kp_embedding_map,
    tag_name_map,
    w_sem=0.45,
    w_kp=0.35,
    w_topic=0.20,
    top_k=10,
):
    try:
        target_video_idx = df.index[df["filename"] == video_id].tolist()[0]
    except IndexError:
        st.warning(f"找不到影片：{video_id}")
        return pd.DataFrame(), []

    # 1. 語意層 (Semantic Layer)
    sem_raw_scores = cosine_similarity([video_vectors[target_video_idx]], video_vectors)[0]
    sem_layer = {}
    for i, s in enumerate(sem_raw_scores):
        if i == target_video_idx:
            continue
        other_vid_node = f"VID::{df.iloc[i]['filename']}"
        sem_layer[other_vid_node] = s

    # 2. 標籤/知識點層 (Tag/Knowledge Point Layer) - unique to v2
    kp_layer = {}
    for i in range(len(df)):
        if i == target_video_idx:
            continue
        other_vid_node = f"VID::{df.iloc[i]['filename']}"
        kp_score = compute_kp_similarity_score(df, target_video_idx, i, kp_embedding_map)
        kp_layer[other_vid_node] = kp_score

    # 3. 主題層 (Topic Layer)
    topic_layer = {}
    target_topic_id = df.loc[target_video_idx, "video_topic_id_reduced"]
    for i in range(len(df)):
        if i == target_video_idx:
            continue
        other_vid_node = f"VID::{df.iloc[i]['filename']}"
        if df.loc[i, "video_topic_id_reduced"] == target_topic_id:
            sim_val = sem_layer.get(other_vid_node, 0)  # Get unnormalized semantic score
            topic_layer[other_vid_node] = 0.5 + sim_val / 2
        else:
            topic_layer[other_vid_node] = 0.0

    # 4. 合併與正規化
    all_nodes = set(sem_layer.keys()) | set(kp_layer.keys()) | set(topic_layer.keys())
    total_scores = {}

    sem_norm = normalize_layer(sem_layer)
    kp_norm = normalize_layer(kp_layer)
    topic_norm = normalize_layer(topic_layer)

    for n in all_nodes:
        total_scores[n] = w_sem * sem_norm.get(n, 0) + w_kp * kp_norm.get(n, 0) + w_topic * topic_norm.get(n, 0)

    # 5. 結果整理
    recs = sorted(total_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

    out = []
    for v_node, score in recs:
        v_clean = v_node.replace("VID::", "")
        vid_row = df[df["filename"] == v_clean].iloc[0]
        tags_for_video = get_video_tags(vid_row, tag_name_map)
        out.append(
            {
                "video": v_clean,
                "semantic": round(sem_norm.get(v_node, 0), 3),
                "knowledge": round(kp_norm.get(v_node, 0), 3),
                "topic": round(topic_norm.get(v_node, 0), 3),
                "score": round(score, 3),
                "topic_label": vid_row["video_topic_label_reduced"],
                "video_tags": "、".join(tags_for_video),
            }
        )

    result_df = pd.DataFrame(out)
    source_tags = get_video_tags(df.iloc[target_video_idx], tag_name_map)

    return result_df, source_tags


# --- Graph Reconstruction --- #
def reconstruct_graph(df, all_kps, kp_vectors, kp_index_map, KP_SIM_THRESHOLD=0.65):
    G_full = nx.Graph()

    # Add video nodes
    for idx, row in df.iterrows():
        vid = f"VID::{row['filename']}"
        G_full.add_node(vid, type="video", topic_id=row["video_topic_id_reduced"], topic_label=row["video_topic_label_reduced"])

        # Add knowledge point nodes and video-kp edges
        if isinstance(row["knowledge_points"], list):
            for kp_dict in row["knowledge_points"]:
                kp_label, _ = normalize_kp(kp_dict)
                if kp_label:
                    kp_node = f"KP::{kp_label}"
                    G_full.add_node(kp_node, type="knowledge")
                    G_full.add_edge(vid, kp_node, relation="HAS_TOPIC")

    # Add similar knowledge point edges
    kp_vec_map = {label: kp_vectors[idx] for label, idx in kp_index_map.items()}
    kp_names = list(kp_vec_map.keys())
    kp_vecs = np.array([kp_vec_map[name] for name in kp_names])

    if len(kp_vecs) > 1:
        sim_mat = cosine_similarity(kp_vecs)
        for i in range(len(kp_names)):
            for j in range(i + 1, len(kp_names)):
                if sim_mat[i, j] >= KP_SIM_THRESHOLD:
                    G_full.add_edge(f"KP::{kp_names[i]}", f"KP::{kp_names[j]}", relation="SIMILAR", weight=float(sim_mat[i, j]))
    return G_full


# --- Data Loading --- #
@st.cache_data
def load_data():
    OUTPUT_DIR = "./streamlit_data"
    # Ensure data directory exists
    if not os.path.exists(OUTPUT_DIR):
        st.error(f"資料目錄 '{OUTPUT_DIR}' 未找到。請確保所有必要的數據文件都已解壓縮到此目錄中。")
        st.stop()

    df = pd.read_csv(os.path.join(OUTPUT_DIR, "df.csv"))

    # Convert string representations of lists/dicts/arrays back to actual objects
    df["video_vector"] = df["video_vector"].apply(ast.literal_eval).apply(np.array)
    df["knowledge_points"] = df["knowledge_points"].apply(json.loads)
    df["knowledge_labels"] = df["knowledge_labels"].apply(json.loads)
    df["kp_predicted"] = df["kp_predicted"].apply(json.loads)

    kp_vectors = np.load(os.path.join(OUTPUT_DIR, "kp_vectors.npy"))
    with open(os.path.join(OUTPUT_DIR, "kp_index_map.json"), "r", encoding="utf-8") as f:
        kp_index_map = json.load(f)
    with open(os.path.join(OUTPUT_DIR, "tag_name_map.json"), "r", encoding="utf-8") as f:
        tag_name_map = json.load(f)
    video_vectors = np.load(os.path.join(OUTPUT_DIR, "video_vectors.npy"))
    with open(os.path.join(OUTPUT_DIR, "all_kps.json"), "r", encoding="utf-8") as f:
        all_kps = json.load(f)

    G_full = reconstruct_graph(df, all_kps, kp_vectors, kp_index_map)

    kp_embedding_map = build_kp_embedding_map(df, kp_vectors, kp_index_map)

    return df, kp_vectors, kp_index_map, tag_name_map, video_vectors, all_kps, G_full, kp_embedding_map


# --- Streamlit App --- #
def main():
    st.set_page_config(layout="wide", page_title="影片內容推薦系統")

    st.title("影片內容推薦系統")
    st.markdown("--- ")

    # Load Data
    df, kp_vectors, kp_index_map, tag_name_map, video_vectors, all_kps, G_full, kp_embedding_map = load_data()

    # Sidebar for selection
    st.sidebar.header("推薦設定")
    video_options = df["filename"].tolist()
    selected_video = st.sidebar.selectbox("選擇一個影片", video_options)

    recommendation_type = st.sidebar.radio("選擇推薦方式", ("混合推薦 (知識點版本)", "混合推薦 (標籤版本)"), index=0)
    top_k = st.sidebar.slider("顯示推薦影片數量", min_value=1, max_value=20, value=10)

    st.sidebar.markdown("--- ")
    st.sidebar.write("**當前選擇影片資訊**")
    if selected_video:
        selected_row = df[df["filename"] == selected_video].iloc[0]
        st.sidebar.write(f"**主題:** {selected_row['video_topic_label_reduced']}")
        source_tags = get_video_tags(selected_row, tag_name_map)
        if source_tags:
            st.sidebar.write(f"**相關標籤:** {', '.join(source_tags)}")
        else:
            st.sidebar.write("**相關標籤:** 無")

    st.markdown("### 推薦結果")

    if selected_video:
        recs_df = pd.DataFrame()
        # source_tags_display is not directly used for display in main area, but for selected video info in sidebar

        if recommendation_type == "混合推薦 (知識點版本)":
            recs_df = recommend_hybrid_v1(selected_video, G_full, df, video_vectors, top_k=top_k)
            if not recs_df.empty:
                recs_df["video_tags"] = recs_df["video"].apply(lambda v: ", ".join(get_video_tags(df[df["filename"] == v].iloc[0], tag_name_map)))
        else:  # 混合推薦 (標籤版本)
            recs_df, _ = recommend_hybrid_v2(selected_video, df, video_vectors, kp_embedding_map, tag_name_map, top_k=top_k)

        if not recs_df.empty:
            st.write(f"基於影片 **{selected_video}** 的推薦列表 ({recommendation_type}):")
            st.dataframe(recs_df.style.format({"semantic": "{:.3f}", "knowledge": "{:.3f}", "topic": "{:.3f}", "score": "{:.3f}"}))
        else:
            st.info("沒有找到推薦影片。")

    st.markdown("--- ")
    st.markdown("### 影片語意分佈視覺化")
    umap_html_path = "video_umap_interactive.html"
    if os.path.exists(umap_html_path):
        with open(umap_html_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        st.components.v1.html(html_content, height=800, scrolling=True)
    else:
        st.warning(f"無法找到 `video_umap_interactive.html` 檔案。請確認已生成並放在正確的路徑。")

    st.markdown("--- ")
    st.markdown("### 影片與知識點/標籤關係網路圖 (核心影片)")
    graph_html_path = "video_network_graph.html"
    if os.path.exists(graph_html_path):
        with open(graph_html_path, "r", encoding="utf-8") as f:
            html_content = f.read()
        st.components.v1.html(html_content, height=800, scrolling=True)
    else:
        st.warning(f"無法找到 `video_network_graph.html` 檔案。請確認已生成並放在正確的路徑。")


if __name__ == "__main__":
    main()
