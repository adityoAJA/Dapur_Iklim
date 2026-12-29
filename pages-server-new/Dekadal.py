import streamlit as st
import xarray as xr
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import geopandas as gpd
import glob
import warnings
import os
import re
import cftime
from streamlit_option_menu import option_menu
from auth import authenticate
from datetime import datetime, timedelta

# Set layout
st.set_page_config(
        page_title="Dashboard Perubahan Iklim",
        page_icon="🏠",
        layout="wide",
        initial_sidebar_state="expanded"
    )
st.logo('media/logo-new-ok.png') # logo pada sidebar

# Membaca file CSS
with open("data/style_new.css") as f:
    st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Fungsi untuk memeriksa expiry time
def check_expiry():
    if 'login_time' in st.session_state and 'expiry_minutes' in st.session_state:
        expiry_duration = timedelta(minutes=st.session_state['expiry_minutes'])
        current_time = datetime.now()
        if current_time - st.session_state['login_time'] > expiry_duration:
            st.session_state['authentication_status'] = False
            st.rerun()

# form login
authenticator, name = authenticate()

if authenticator:
    check_expiry()  # Cek expiry time
    st.write(f'Halo *{name}*, Selamat Datang')
    logout_placeholder = st.sidebar.empty()

    def _file_mtime(path):
        try:
            return os.path.getmtime(path) if os.path.exists(path) else 0
        except Exception:
            return 0

    @st.cache_data
    def _load_prov_geojson_cached(path, mtime=0):
        gdf = gpd.read_file(path).to_crs("EPSG:4326")
        gdf["geometry"] = gdf["geometry"].simplify(0.02, preserve_topology=True)
        return gdf.__geo_interface__

    def get_prov_geojson():
        path = "shapefile/38_Provinsi_Indonesia.json"
        mtime = _file_mtime(path)
        s_key = f"dek_prov_geojson_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = _load_prov_geojson_cached(path, mtime=mtime)
        return st.session_state[s_key]

    @st.cache_data
    def _load_metadata_cached(path, mtime=0):
        return pd.read_excel(path)

    def get_dekadal_metadata(path):
        mtime = _file_mtime(path)
        s_key = f"dek_meta_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = _load_metadata_cached(path, mtime=mtime)
        return st.session_state[s_key]
    
    def display_Hujan():
        # Lazy selector agar tidak menjalankan tahunan & bulanan bersamaan
        active_hujan = st.radio("Pilih Periode Prediksi:", ["Prediksi Tahunan", "Prediksi Bulanan"], horizontal=True, key="dekadal_hujan_tab")
        if active_hujan == "Prediksi Tahunan":
            warnings.filterwarnings("ignore")

            # ==============================================
            # CACHE: Load dataset per file path
            # ==============================================
            @st.cache_resource
            def load_annual_dataset(file_path):
                return xr.open_dataset(file_path, decode_times=True)

            # ==============================================
            # CACHE: Preprocess data per (file, dekade)
            # Returns lightweight numpy arrays
            # ==============================================
            @st.cache_data
            def get_processed_annual_data(file_path, dec_start, dec_end):
                ds = load_annual_dataset(file_path)
                if "quantile_mapping" not in ds:
                    raise ValueError("Variabel 'quantile_mapping' tidak ditemukan.")

                da = ds["quantile_mapping"]  # (time, lat, lon)
                time_dt = pd.to_datetime(da.time.values)
                years_all = np.array([t.year for t in time_dt])

                # Filter dekade
                mask = (years_all >= dec_start) & (years_all <= dec_end)
                time_idx = np.where(mask)[0]

                if len(time_idx) == 0:
                    return None

                da_vals = da.isel(time=time_idx).values  # (T, lat, lon)
                years_in_period = years_all[time_idx]

                # Normal 1991–2020
                ref_mask = (years_all >= 1991) & (years_all <= 2020)
                if np.any(ref_mask):
                    da_ref_vals = da.isel(time=np.where(ref_mask)[0]).mean(dim="time").values
                else:
                    da_ref_vals = da.mean(dim="time").values

                lat = ds.lat.values
                lon = ds.lon.values

                return {
                    "da_vals": da_vals,
                    "years": years_in_period,
                    "da_ref_mean": da_ref_vals,
                    "lat": lat,
                    "lon": lon,
                    "n_years": len(years_in_period)
                }

            # ==============================================
            # CACHE: Nearest grid index
            # ==============================================
            @st.cache_data
            def find_nearest_grid_index(lat_arr, lon_arr, target_lat, target_lon):
                lat_idx = int(np.argmin(np.abs(np.asarray(lat_arr) - target_lat)))
                lon_idx = int(np.argmin(np.abs(np.asarray(lon_arr) - target_lon)))
                return lat_idx, lon_idx

            # ==============================================
            # MAIN APP — TAHUNAN
            # ==============================================
            st.title("Prediksi Curah Hujan Tahunan Per Dekade")
            with st.expander("Definisi:"):
                st.info("Berisi informasi prediksi curah hujan tahunan menggunakan data GCM EC-Earth dari dari Project DCPP CMIP6. " \
                "Setiap data DCPP memiliki sebuah initial time dan memiliki 10 tahun panjang data dari initial time tersebut. " \
                "Panjang data selama 10 tahun tersebut biasa disebut lead time, sebagai contoh tahun 1971 untuk lead time 1 " \
                "diakses dari data initial time tahun 1970 (s1970) atau setahun sebelumnya, atau contoh lain tahun 2000 " \
                "untuk lead time 5 diakses dari data initial time s1995 atau 5 tahun sebelumnya.")

            # === 0. Folder dan file ===
            data_folder = "data/dcpp/tahunan_new/pr/"
            if not os.path.isdir(data_folder):
                st.error("Folder tidak ditemukan.")
                st.stop()

            files = sorted(glob.glob(os.path.join(data_folder, "*.nc")))
            if not files:
                st.warning("Tidak ada file .nc dalam folder ini.")
                st.stop()

            # === 0b. Shapefile (Simplified & Cached GeoJSON) ===
            PROV_GEOJSON = get_prov_geojson()

            # === 1. Lead Time ===
            lead_times = []
            file_lt_map = {}
            for f in files:
                match = re.search(r"lt-(\d+)_", os.path.basename(f))
                if match:
                    lt = int(match.group(1))
                    lead_times.append(lt)
                    file_lt_map[lt] = f

            if not lead_times:
                st.error("Tidak ada lead time valid di nama file.")
                st.stop()

            selected_lt = st.select_slider("🕒 Pilih Lead Time:", sorted(set(lead_times)), key="tahunan_pr")
            file_path = file_lt_map[selected_lt]

            # === 2. Periode Dekade ===
            base_decades = [(y, y + 9) for y in range(1971, 2021, 10)] + [(2021, 2030)]
            years_full = np.arange(1961, 2022)
            final_decades = []
            for s, e in base_decades:
                n = len([y for y in years_full if s <= y <= e])
                if n > 0:
                    final_decades.append((s, e, n))

            decade_labels = [f"{s}–{e}" for s, e, _ in final_decades]
            selected_periode = st.selectbox("Periode Dekade", decade_labels, key="tahunan_pr1")
            idx = decade_labels.index(selected_periode)
            dec_start, dec_end, _ = final_decades[idx]

            # === 3. Load & Process Data (CACHED!) ===
            data_result = get_processed_annual_data(file_path, dec_start, dec_end)

            if data_result is None:
                st.error(f"Tidak ada data untuk periode {dec_start}–{dec_end}.")
                st.stop()

            da_vals = data_result["da_vals"]          # (T, lat, lon)
            years = data_result["years"]
            da_ref_mean = data_result["da_ref_mean"]
            lat = data_result["lat"]
            lon = data_result["lon"]
            n_years = data_result["n_years"]

            # Warning jika <10 tahun
            if n_years < 10:
                tahun_str = ", ".join(map(str, sorted(years)))
                st.warning(
                    f"Periode {dec_start}–{dec_end} pada lead time {selected_lt} hanya memiliki {n_years} tahun data "
                    f"untuk bulan ini: {tahun_str}."
                )

            # Hitung rata-rata dekade
            da_dec_mean = np.nanmean(da_vals, axis=0)

            # Hitung rasio
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                da_ratio = (da_dec_mean / da_ref_mean) * 100

            # === 4. Mode Peta ===
            mode = st.selectbox(
                "🗺️ Pilihan Peta:",
                ["Rata-rata Tahunan", "Perbandingan terhadap Normal 1991–2020"],
                key="tahunan_pr2"
            )

            if mode == "Rata-rata Tahunan":
                plot_data = da_dec_mean
                title = f"Rata-rata Curah Hujan Tahunan periode {dec_start}–{dec_end}"
                cmap_use = "BrBg"
                cbar_label = "Curah Hujan (mm/tahun)"
                cmin, cmax = 1000, 5000
            else:
                plot_data = da_ratio
                title = f"Perbandingan Curah Hujan {selected_periode} terhadap Normal (1991–2020)"
                cmap_use = "RdYlGn"
                cbar_label = "Persentase (%)"
                cmin, cmax = 85, 115

            # === 5. Visualisasi Peta ===
            Lon2d, Lat2d = np.meshgrid(lon, lat)
            val_flat = plot_data.ravel()
            lat_flat = Lat2d.ravel()
            lon_flat = Lon2d.ravel()

            valid = np.isfinite(val_flat)
            lat_valid = lat_flat[valid]
            lon_valid = lon_flat[valid]
            val_valid = val_flat[valid]

            fig_map = go.Figure()
            fig_map.add_trace(go.Scattermapbox(
                lat=lat_valid,
                lon=lon_valid,
                mode='markers',
                marker=dict(
                    size=2.2,
                    color=val_valid,
                    colorscale=cmap_use,
                    cmin=cmin,
                    cmax=cmax,
                    colorbar=dict(title=cbar_label, orientation='h', x=0.5, y=-0.15, len=0.9, thickness=15)
                ),
                customdata=val_valid,
                hovertemplate=f"Lat: %{{lat:.2f}}<br>Lon: %{{lon:.2f}}<br>{cbar_label}: %{{customdata:.1f}}<extra></extra>"
            ))

            fig_map.update_layout(
                title=dict(text=title, x=0.5, y=0.98, xanchor="center", font=dict(size=18)),
                mapbox=dict(
                    style="open-street-map",
                    center=dict(lat=-2, lon=118),
                    zoom=3.9,
                    layers=[{
                        "source": PROV_GEOJSON,
                        "type": "line",
                        "color": "black",
                        "line": {"width": 0.8}
                    }]
                ),
                margin=dict(r=0, t=60, l=0, b=50),
                height=600
            )

            st.plotly_chart(fig_map, use_container_width=True)
            st.divider()

            # === 6. Grafik Timeseries ===
            st.subheader("Grafik Rata-rata Tahunan Per Dekade")

            # Fungsi kategorisasi (letakkan di luar blok if/else, cukup sekali)
            def categorize_anomaly(value):
                if np.isnan(value) or value == 0:
                    return "No Data"
                elif value < 85:
                    return "Kering (<85%)"
                elif value <= 115:
                    return "Normal (85-115%)"
                else:
                    return "Basah (>115%)"

            metadata_path = "data/metadata-new.xlsx"
            use_station = False
            if os.path.exists(metadata_path):
                metadata = get_dekadal_metadata(metadata_path)
                use_station = st.toggle("Tampilkan grafik per stasiun", key="tahunan_pr3")

            if not use_station:
                # Rata-rata nasional
                if mode == "Rata-rata Tahunan":
                    ts_vals = np.nanmean(da_vals, axis=(1, 2))
                    ylabel = "Curah Hujan (mm/tahun)"
                    bar_color = "#33BE7D" 
                    y_range = [100, 5500]

                    fig_ts = px.bar(x=years, y=ts_vals, labels={"x": "Tahun", "y": ylabel})
                    fig_ts.update_traces(marker_color=bar_color)
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=y_range, fixedrange=True),
                        margin=dict(r=0, t=80, l=0, b=50),
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

                else:  # <<< MODE PERBANDINGAN (NASIONAL) — DIPERBARUI
                    ratios = []
                    for i in range(da_vals.shape[0]):
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore")
                            r = (da_vals[i] / da_ref_mean) * 100
                        ratios.append(np.nanmean(r))
                    ts_vals = np.array(ratios)
                    ylabel = "Persentase terhadap Normal (%)"

                    # Kategorisasi
                    categories = [categorize_anomaly(v) for v in ts_vals]
                    color_map = {
                        "Kering (<85%)": "#d73027",      # Merah pekat
                        "Normal (85–115%)": "#ffffbf",   # Krem/netral
                        "Basah (>115%)": "#1a9850",      # Hijau
                        "No Data": "#cccccc"
                    }

                    fig_ts = px.bar(
                        x=years,
                        y=ts_vals,
                        color=categories,
                        color_discrete_map=color_map,
                        labels={"x": "Tahun", "y": ylabel},
                        text=ts_vals
                    )
                    fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                    fig_ts.add_hline(y=85, line_dash="dot", line_color="darkgray")
                    fig_ts.add_hline(y=115, line_dash="dot", line_color="darkgray")
                    fig_ts.update_layout(
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=[50, 150], fixedrange=True),
                        legend=dict(
                                orientation="h",
                                yanchor="top",
                                y=-0.2,
                                xanchor="center",
                                x=0.5,
                                title_text=""
                            ),
                        margin=dict(r=0, t=80, l=0, b=50),
                        showlegend=True
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

            else:
                station_list = metadata["Stasiun"].dropna().unique().tolist()
                if not station_list:
                    st.error("Tidak ada stasiun dalam metadata.")
                else:
                    selected_station = st.selectbox("Pilih Stasiun", station_list, key="tahunan_pr4")
                    row = metadata[metadata["Stasiun"] == selected_station].iloc[0]
                    st_lat, st_lon = row["Lat"], row["Lon"]
                    st.info(f"**Koordinat:** {st_lat:.3f}, {st_lon:.3f}")

                    lat_idx, lon_idx = find_nearest_grid_index(tuple(lat), tuple(lon), st_lat, st_lon)
                    ts_vals = da_vals[:, lat_idx, lon_idx]

                    if mode == "Rata-rata Tahunan":
                        plot_vals = ts_vals
                        ylabel = "Curah Hujan (mm/tahun)"
                        bar_color = "#BF501C" 
                        y_range = [100, 5500]

                        fig_ts = px.bar(x=years, y=plot_vals, labels={"x": "Tahun", "y": ylabel})
                        fig_ts.update_traces(marker_color=bar_color)
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=20)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=y_range, fixedrange=True),
                            margin=dict(r=0, t=80, l=0, b=50),
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

                    else:  # <<< MODE PERBANDINGAN (PER STASIUN) — DIPERBARUI
                        norm_val = da_ref_mean[lat_idx, lon_idx]
                        if np.isnan(norm_val) or norm_val == 0:
                            st.warning("Nilai normal tidak valid di stasiun ini.")
                            plot_vals = np.full_like(ts_vals, np.nan)
                        else:
                            plot_vals = (ts_vals / norm_val) * 100
                        ylabel = "Persentase terhadap Normal (%)"

                        # Kategorisasi
                        categories = [categorize_anomaly(v) for v in plot_vals]
                        color_map = {
                            "Kering (<85%)": "#d73027",
                            "Normal (85–115%)": "#ffffbf",
                            "Basah (>115%)": "#1a9850",
                            "No Data": "#cccccc"
                        }

                        fig_ts = px.bar(
                            x=years,
                            y=plot_vals,
                            color=categories,
                            color_discrete_map=color_map,
                            labels={"x": "Tahun", "y": ylabel},
                            text=plot_vals
                        )
                        fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                        fig_ts.add_hline(y=85, line_dash="dot", line_color="darkgray")
                        fig_ts.add_hline(y=115, line_dash="dot", line_color="darkgray")
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=20)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=[50, 150], fixedrange=True),
                            legend=dict(
                                    orientation="h",
                                    yanchor="top",
                                    y=-0.2,
                                    xanchor="center",
                                    x=0.5,
                                    title_text=""
                                ),
                            margin=dict(r=0, t=80, l=0, b=50),
                            showlegend=True
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

        elif active_hujan == "Prediksi Bulanan":
            warnings.filterwarnings("ignore")
            # ==============================================
            # CACHE: Load dataset per file path (xr.Dataset is not serializable)
            # ==============================================
            @st.cache_resource
            def load_dataset_cached(file_path):
                return xr.open_dataset(file_path, decode_times=True)

            # ==============================================
            # CACHE: Preprocess data per (file, bulan, dekade)
            # Returns lightweight numpy arrays + metadata
            # ==============================================
            @st.cache_data
            def get_processed_monthly_data(file_path, selected_month, dec_start, dec_end):
                ds = load_dataset_cached(file_path)
                if "quantile_mapping" not in ds:
                    raise ValueError("Variabel 'quantile_mapping' tidak ditemukan.")
                
                da = ds["quantile_mapping"]  # (time, lat, lon)
                time_dt = pd.to_datetime(da.time.values)
                years_all = np.array([t.year for t in time_dt])
                months_all = np.array([t.month for t in time_dt])

                # Filter: dekade + bulan
                mask = (years_all >= dec_start) & (years_all <= dec_end) & (months_all == selected_month)
                time_idx = np.where(mask)[0]

                if len(time_idx) == 0:
                    return None

                # Ekstrak data untuk periode + bulan
                da_vals = da.isel(time=time_idx).values  # (T, lat, lon) → numpy
                years_in_period = years_all[time_idx]

                # Hitung normal 1991–2020 (untuk bulan yang sama)
                ref_mask = (years_all >= 1991) & (years_all <= 2020) & (months_all == selected_month)
                if np.any(ref_mask):
                    da_ref_vals = da.isel(time=np.where(ref_mask)[0]).mean(dim="time").values
                else:
                    da_ref_vals = da.mean(dim="time").values  # fallback

                lat = ds.lat.values
                lon = ds.lon.values

                return {
                    "da_vals": da_vals,               # (T, lat, lon)
                    "years": years_in_period,         # (T,)
                    "da_ref_mean": da_ref_vals,       # (lat, lon)
                    "lat": lat,
                    "lon": lon,
                    "n_years": len(years_in_period)
                }

            # ==============================================
            # CACHE: Nearest grid index for station
            # ==============================================
            @st.cache_data
            def find_nearest_grid_index(lat_arr, lon_arr, target_lat, target_lon):
                lat_arr = np.asarray(lat_arr)
                lon_arr = np.asarray(lon_arr)
                lat_idx = int(np.argmin(np.abs(lat_arr - target_lat)))
                lon_idx = int(np.argmin(np.abs(lon_arr - target_lon)))
                return lat_idx, lon_idx

            # ==============================================
            # MAIN APP
            # ==============================================
            st.title("Prediksi Curah Hujan Bulanan Per Dekade")
            with st.expander("Definisi:"):
                st.info("Berisi informasi prediksi curah hujan bulanan menggunakan data GCM EC-Earth dari dari Project DCPP CMIP6. " \
                "Setiap data DCPP memiliki sebuah initial time dan memiliki 10 tahun panjang data dari initial time tersebut. " \
                "Panjang data selama 10 tahun tersebut biasa disebut lead time, sebagai contoh tahun 1971 untuk lead time 1 " \
                "diakses dari data initial time tahun 1970 (s1970) atau setahun sebelumnya, atau contoh lain tahun 2000 " \
                "untuk lead time 5 diakses dari data initial time s1995 atau 5 tahun sebelumnya.")

            # === 0. Cek folder dan file ===
            data_folder = "data/dcpp/bulanan_new/pr/"
            if not os.path.isdir(data_folder):
                st.error("Folder tidak ditemukan.")
                st.stop()

            files = sorted(glob.glob(os.path.join(data_folder, "*.nc")))
            if not files:
                st.warning("Tidak ada file .nc dalam folder ini.")
                st.stop()

            # === 0b. Load shapefile (Simplified & Cached GeoJSON) ===
            PROV_GEOJSON = get_prov_geojson()

            # === 1. Pilih Lead Time ===
            lead_times = []
            file_lt_map = {}
            for f in files:
                match = re.search(r"lt-(\d+)_", os.path.basename(f))
                if match:
                    lt = int(match.group(1))
                    lead_times.append(lt)
                    file_lt_map[lt] = f

            if not lead_times:
                st.error("Tidak ada lead time valid di nama file.")
                st.stop()

            selected_lt = st.select_slider("🕒 Pilih Lead Time:", sorted(set(lead_times)), key='lt')
            file_path = file_lt_map[selected_lt]

            # === 2. Pilih Periode Dekade ===
            base_decades = [(y, y + 9) for y in range(1971, 2021, 10)] + [(2021, 2030)]
            years_all_full = np.arange(1961, 2022)  # sesuai data 1961–2021
            final_decades = []
            for s, e in base_decades:
                n = len([y for y in years_all_full if s <= y <= e])
                if n > 0:
                    final_decades.append((s, e, n))

            decade_labels = [f"{s}–{e}" for s, e, _ in final_decades]
            selected_periode = st.selectbox("Periode Dekade", decade_labels, key='decade')
            idx = decade_labels.index(selected_periode)
            dec_start, dec_end, _ = final_decades[idx]

            # === 3. Pilih Bulan ===
            bulan_nama = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
                        "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
            selected_month = st.selectbox(
                "📅 Pilih Bulan",
                list(range(1, 13)),
                format_func=lambda x: f"{x}. {bulan_nama[x-1]}",
                key='bulan'
            )

            # === 4. Load & Process Data (CACHED!) ===
            data_result = get_processed_monthly_data(file_path, selected_month, dec_start, dec_end)

            if data_result is None:
                st.error(f"Tidak ada data untuk bulan {bulan_nama[selected_month-1]} dalam periode {dec_start}–{dec_end}.")
                st.stop()

            da_vals = data_result["da_vals"]          # (T, lat, lon)
            years = data_result["years"]
            da_ref_mean = data_result["da_ref_mean"]  # (lat, lon)
            lat = data_result["lat"]
            lon = data_result["lon"]
            n_years = data_result["n_years"]

            # Warning jika <10 tahun
            if n_years < 10:
                tahun_str = ", ".join(map(str, sorted(years)))
                st.warning(
                    f"Periode {dec_start}–{dec_end} pada lead time {selected_lt} hanya memiliki {n_years} tahun data "
                    f"untuk bulan ini: {tahun_str}."
                )

            # Hitung rata-rata dekade
            da_dec_mean = np.nanmean(da_vals, axis=0)  # (lat, lon)

            # Hitung rasio terhadap normal
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                da_ratio = (da_dec_mean / da_ref_mean) * 100

            # === 5. Mode Peta ===
            mode = st.selectbox(
                "🗺️ Pilihan Peta:",
                ["Rata-rata Bulanan", "Perbandingan terhadap Normal 1991–2020"],
                key='mode'
            )

            bulan_str = bulan_nama[selected_month - 1]
            if mode == "Rata-rata Bulanan":
                plot_data = da_dec_mean
                title = f"Rata-rata Curah Hujan Bulan {bulan_str} periode {dec_start}–{dec_end}"
                cmap_use = "brbg"
                cbar_label = "Curah Hujan (mm/bulan)"
                cmin, cmax = 10, 500
            else:
                plot_data = da_ratio
                title = f"Anomali Bulan {bulan_str} {selected_periode} terhadap Normal (1991–2020)"
                cmap_use = "RdYlGn"
                cbar_label = "Persentase (%)"
                cmin, cmax = 85, 115

            # === 6. Peta ===
            Lon2d, Lat2d = np.meshgrid(lon, lat)
            val_flat = plot_data.ravel()
            lat_flat = Lat2d.ravel()
            lon_flat = Lon2d.ravel()

            valid = np.isfinite(val_flat)
            lat_valid = lat_flat[valid]
            lon_valid = lon_flat[valid]
            val_valid = val_flat[valid]

            fig_map = go.Figure()
            fig_map.add_trace(go.Scattermapbox(
                lat=lat_valid,
                lon=lon_valid,
                mode='markers',
                marker=dict(
                    size=2.2,
                    color=val_valid,
                    colorscale=cmap_use,
                    cmin=cmin,
                    cmax=cmax,
                    colorbar=dict(title=cbar_label, orientation='h', x=0.5, y=-0.15, len=0.9, thickness=15)
                ),
                customdata=val_valid,
                hovertemplate=f"Lat: %{{lat:.2f}}<br>Lon: %{{lon:.2f}}<br>{cbar_label}: %{{customdata:.1f}}<extra></extra>"
            ))

            fig_map.update_layout(
                title=dict(text=title, x=0.5, y=0.98, xanchor="center", font=dict(size=18)),
                mapbox=dict(
                    style="open-street-map",
                    center=dict(lat=-2, lon=118),
                    zoom=3.9,
                    layers=[{
                        "source": PROV_GEOJSON,
                        "type": "line",
                        "color": "black",
                        "line": {"width": 0.8}
                    }]
                ),
                margin=dict(r=0, t=60, l=0, b=50),
                height=600
            )

            st.plotly_chart(fig_map, use_container_width=True)
            st.divider()

            # === 7. Grafik Timeseries ===
            st.subheader("Grafik Rata-rata Bulanan Per Dekade")

            # Fungsi kategorisasi (cukup sekali, bisa di luar blok if jika dipakai di tempat lain)
            def categorize_anomaly(value):
                if np.isnan(value) or value == 0:
                    return "No Data"
                elif value < 85:
                    return "Kering (<85%)"
                elif value <= 115:
                    return "Normal (85–115%)"
                else:
                    return "Basah (>115%)"

            metadata_path = "data/metadata-new.xlsx"
            use_station = False
            if os.path.exists(metadata_path):
                metadata = get_dekadal_metadata(metadata_path)
                use_station = st.toggle("Tampilkan grafik per stasiun", key='station_toggle')

            if not use_station:
                # Rata-rata nasional
                if mode == "Rata-rata Bulanan":
                    ts_vals = np.nanmean(da_vals, axis=(1, 2))
                    ylabel = "Curah Hujan (mm/bulan)"
                    bar_color = "#386DBB"  # Biru untuk absolut bulanan
                    y_range = [0, 500]

                    fig_ts = px.bar(x=years, y=ts_vals, labels={"x": "Tahun", "y": ylabel})
                    fig_ts.update_traces(marker_color=bar_color, texttemplate='%{y:.1f}', textposition='outside')
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=y_range, fixedrange=True),
                        margin=dict(r=0, t=80, l=0, b=50),
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

                else:  # <<< MODE PERBANDINGAN (NASIONAL) — DIPERBARUI
                    ratios = []
                    for i in range(da_vals.shape[0]):
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore")
                            r = (da_vals[i] / da_ref_mean) * 100
                        ratios.append(np.nanmean(r))
                    ts_vals = np.array(ratios)
                    ylabel = "Persentase terhadap Normal (%)"

                    # Kategorisasi
                    categories = [categorize_anomaly(v) for v in ts_vals]
                    color_map = {
                        "Kering (<85%)": "#d73027",      # Merah pekat
                        "Normal (85–115%)": "#ffffbf",   # Krem/netral
                        "Basah (>115%)": "#1a9850",      # Hijau
                        "No Data": "#cccccc"
                    }

                    fig_ts = px.bar(
                        x=years,
                        y=ts_vals,
                        color=categories,
                        color_discrete_map=color_map,
                        labels={"x": "Tahun", "y": ylabel},
                        text=ts_vals
                    )
                    fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                    fig_ts.add_hline(y=85, line_dash="dot", line_color="darkgray")
                    fig_ts.add_hline(y=115, line_dash="dot", line_color="darkgray")
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=[50, 150], fixedrange=True),
                        legend=dict(
                                orientation="h",
                                yanchor="top",
                                y=-0.2,
                                xanchor="center",
                                x=0.5,
                                title_text=""
                            ),
                        margin=dict(r=0, t=80, l=0, b=50),
                        showlegend=True
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

            else:
                station_list = metadata["Stasiun"].dropna().unique().tolist()
                if not station_list:
                    st.error("Tidak ada stasiun dalam metadata.")
                else:
                    selected_station = st.selectbox("Pilih Stasiun", station_list, key='station_select')
                    row = metadata[metadata["Stasiun"] == selected_station].iloc[0]
                    st_lat, st_lon = row["Lat"], row["Lon"]
                    st.info(f"**Koordinat:** {st_lat:.3f}, {st_lon:.3f}")

                    lat_idx, lon_idx = find_nearest_grid_index(tuple(lat), tuple(lon), st_lat, st_lon)
                    ts_vals = da_vals[:, lat_idx, lon_idx]

                    if mode == "Rata-rata Bulanan":
                        plot_vals = ts_vals
                        ylabel = "Curah Hujan (mm/bulan)"
                        bar_color = "#386DBB"
                        y_range = [0, 500]

                        fig_ts = px.bar(x=years, y=plot_vals, labels={"x": "Tahun", "y": ylabel})
                        fig_ts.update_traces(marker_color=bar_color, texttemplate='%{y:.1f}', textposition='outside')
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=y_range, fixedrange=True),
                            margin=dict(r=0, t=80, l=0, b=50),
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

                    else:  # <<< MODE PERBANDINGAN (PER STASIUN) — DIPERBARUI
                        norm_val = da_ref_mean[lat_idx, lon_idx]
                        if np.isnan(norm_val) or norm_val == 0:
                            st.warning("Nilai normal tidak valid di stasiun ini.")
                            plot_vals = np.full_like(ts_vals, np.nan)
                        else:
                            plot_vals = (ts_vals / norm_val) * 100
                        ylabel = "Persentase terhadap Normal (%)"

                        # Kategorisasi
                        categories = [categorize_anomaly(v) for v in plot_vals]
                        color_map = {
                            "Kering (<85%)": "#d73027",
                            "Normal (85–115%)": "#ffffbf",
                            "Basah (>115%)": "#1a9850",
                            "No Data": "#cccccc"
                        }

                        fig_ts = px.bar(
                            x=years,
                            y=plot_vals,
                            color=categories,
                            color_discrete_map=color_map,
                            labels={"x": "Tahun", "y": ylabel},
                            text=plot_vals
                        )
                        fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                        fig_ts.add_hline(y=85, line_dash="dot", line_color="darkgray")
                        fig_ts.add_hline(y=115, line_dash="dot", line_color="darkgray")
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=[50, 150], fixedrange=True),
                            legend=dict(
                                    orientation="h",
                                    yanchor="top",
                                    y=-0.2,
                                    xanchor="center",
                                    x=0.5,
                                    title_text=""
                                ),
                            margin=dict(r=0, t=80, l=0, b=50),
                            showlegend=True
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

    def display_Suhu():
        # Lazy selector agar tidak menjalankan tahunan & bulanan bersamaan
        active_suhu = st.radio("Pilih Periode Prediksi:", ["Prediksi Tahunan", "Prediksi Bulanan"], horizontal=True, key="dekadal_suhu_tab")
        if active_suhu == "Prediksi Tahunan":
            warnings.filterwarnings("ignore")

            # ==============================================
            # CACHE: Load dataset per file path
            # ==============================================
            @st.cache_resource
            def load_annual_dataset(file_path):
                return xr.open_dataset(file_path, decode_times=True)
            
            def convert_time_index(da):
                if isinstance(da.time.values[0], cftime.DatetimeNoLeap) or \
                isinstance(da.time.values[0], cftime.Datetime360Day) or \
                isinstance(da.time.values[0], cftime.DatetimeJulian) or \
                isinstance(da.time.values[0], cftime.DatetimeProlepticGregorian):

                    return pd.to_datetime([t.isoformat() for t in da.time.values])

                else:
                    return pd.to_datetime(da.time.values)

            # ==============================================
            # CACHE: Preprocess data per (file, dekade)
            # Returns lightweight numpy arrays
            # ==============================================
            @st.cache_data
            def get_processed_annual_data(file_path, dec_start, dec_end):
                ds = load_annual_dataset(file_path)
                if "quantile_mapping" not in ds:
                    raise ValueError("Variabel 'quantile_mapping' tidak ditemukan.")

                da = ds["quantile_mapping"] - 273 # (time, lat, lon)
                # time_dt = pd.to_datetime(da.time.values)
                time_dt = convert_time_index(da)
                years_all = np.array([t.year for t in time_dt])

                # Filter dekade
                mask = (years_all >= dec_start) & (years_all <= dec_end)
                time_idx = np.where(mask)[0]

                if len(time_idx) == 0:
                    return None

                da_vals = da.isel(time=time_idx).values  # (T, lat, lon)
                years_in_period = years_all[time_idx]

                # Normal 1991–2020
                ref_mask = (years_all >= 1991) & (years_all <= 2020)
                if np.any(ref_mask):
                    da_ref_vals = da.isel(time=np.where(ref_mask)[0]).mean(dim="time").values
                else:
                    da_ref_vals = da.mean(dim="time").values

                lat = ds.lat.values
                lon = ds.lon.values

                return {
                    "da_vals": da_vals,
                    "years": years_in_period,
                    "da_ref_mean": da_ref_vals,
                    "lat": lat,
                    "lon": lon,
                    "n_years": len(years_in_period)
                }

            # ==============================================
            # CACHE: Nearest grid index
            # ==============================================
            @st.cache_data
            def find_nearest_grid_index(lat_arr, lon_arr, target_lat, target_lon):
                lat_idx = int(np.argmin(np.abs(np.asarray(lat_arr) - target_lat)))
                lon_idx = int(np.argmin(np.abs(np.asarray(lon_arr) - target_lon)))
                return lat_idx, lon_idx

            # ==============================================
            # MAIN APP — TAHUNAN
            # ==============================================
            st.title("Prediksi Suhu Udara Tahunan Per Dekade")
            with st.expander("Definisi:"):
                st.info("Berisi informasi prediksi suhu udara tahunan menggunakan data GCM HadGEM3 dari dari Project DCPP CMIP6. " \
                "Setiap data DCPP memiliki sebuah initial time dan memiliki 10 tahun panjang data dari initial time tersebut. " \
                "Panjang data selama 10 tahun tersebut biasa disebut lead time, sebagai contoh tahun 1971 untuk lead time 1 " \
                "diakses dari data initial time tahun 1970 (s1970) atau setahun sebelumnya, atau contoh lain tahun 2000 " \
                "untuk lead time 5 diakses dari data initial time s1995 atau 5 tahun sebelumnya.")

            # === 0. Folder dan file ===
            data_folder = "data/dcpp/tahunan_new/tas/"
            if not os.path.isdir(data_folder):
                st.error("Folder tidak ditemukan.")
                st.stop()

            files = sorted(glob.glob(os.path.join(data_folder, "*.nc")))
            if not files:
                st.warning("Tidak ada file .nc dalam folder ini.")
                st.stop()

            # === 0b. Shapefile (Simplified & Cached GeoJSON) ===
            PROV_GEOJSON = get_prov_geojson()

            # === 1. Lead Time ===
            lead_times = []
            file_lt_map = {}
            for f in files:
                match = re.search(r"lt-(\d+)_", os.path.basename(f))
                if match:
                    lt = int(match.group(1))
                    lead_times.append(lt)
                    file_lt_map[lt] = f

            if not lead_times:
                st.error("Tidak ada lead time valid di nama file.")
                st.stop()

            selected_lt = st.select_slider("🕒 Pilih Lead Time:", sorted(set(lead_times)), key="tahunan_tas")
            file_path = file_lt_map[selected_lt]

            # === 2. Periode Dekade ===
            base_decades = [(y, y + 9) for y in range(1971, 2021, 10)] + [(2021, 2030)]
            years_full = np.arange(1961, 2022)
            final_decades = []
            for s, e in base_decades:
                n = len([y for y in years_full if s <= y <= e])
                if n > 0:
                    final_decades.append((s, e, n))

            decade_labels = [f"{s}–{e}" for s, e, _ in final_decades]
            selected_periode = st.selectbox("Periode Dekade", decade_labels, key="tahunan_tas1")
            idx = decade_labels.index(selected_periode)
            dec_start, dec_end, _ = final_decades[idx]

            # === 3. Load & Process Data (CACHED!) ===
            data_result = get_processed_annual_data(file_path, dec_start, dec_end)

            if data_result is None:
                st.error(f"Tidak ada data untuk periode {dec_start}–{dec_end}.")
                st.stop()

            da_vals = data_result["da_vals"]          # (T, lat, lon)
            years = data_result["years"]
            da_ref_mean = data_result["da_ref_mean"]
            lat = data_result["lat"]
            lon = data_result["lon"]
            n_years = data_result["n_years"]

            # Warning jika <10 tahun
            if n_years < 10:
                tahun_str = ", ".join(map(str, sorted(years)))
                st.warning(
                    f"Periode {dec_start}–{dec_end} pada lead time {selected_lt} hanya memiliki {n_years} tahun data "
                    f"untuk bulan ini: {tahun_str}."
                )

            # Hitung rata-rata dekade
            da_dec_mean = np.nanmean(da_vals, axis=0)

            # Hitung rasio
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                da_ratio = (da_dec_mean / da_ref_mean) * 100

            # === 4. Mode Peta ===
            mode = st.selectbox(
                "🗺️ Pilihan Peta:",
                ["Rata-rata Tahunan", "Perbandingan terhadap Normal 1991–2020"],
                key="tahunan_tas2"
            )

            if mode == "Rata-rata Tahunan":
                plot_data = da_dec_mean
                title = f"Rata-rata Suhu Udara Tahunan periode {dec_start}–{dec_end}"
                cmap_use = "RdBu_r"
                cbar_label = "Suhu Udara (°C/tahun)"
                cmin, cmax = 22, 28
            else:
                plot_data = da_ratio
                title = f"Perbandingan Suhu Udara {selected_periode} terhadap Normal (1991–2020)"
                cmap_use = "RdYlGn"
                cbar_label = "Persentase (%)"
                cmin, cmax = 85, 115

            # === 5. Visualisasi Peta ===
            Lon2d, Lat2d = np.meshgrid(lon, lat)
            val_flat = plot_data.ravel()
            lat_flat = Lat2d.ravel()
            lon_flat = Lon2d.ravel()

            valid = np.isfinite(val_flat)
            lat_valid = lat_flat[valid]
            lon_valid = lon_flat[valid]
            val_valid = val_flat[valid]

            fig_map = go.Figure()
            fig_map.add_trace(go.Scattermapbox(
                lat=lat_valid,
                lon=lon_valid,
                mode='markers',
                marker=dict(
                    size=6.5,
                    color=val_valid,
                    colorscale=cmap_use,
                    cmin=cmin,
                    cmax=cmax,
                    colorbar=dict(title=cbar_label, orientation='h', x=0.5, y=-0.15, len=0.9, thickness=15)
                ),
                customdata=val_valid,
                hovertemplate=f"Lat: %{{lat:.2f}}<br>Lon: %{{lon:.2f}}<br>{cbar_label}: %{{customdata:.1f}}<extra></extra>"
            ))

            fig_map.update_layout(
                title=dict(text=title, x=0.5, y=0.98, xanchor="center", font=dict(size=18)),
                mapbox=dict(
                    style="open-street-map",
                    center=dict(lat=-2, lon=118),
                    zoom=3.9,
                    layers=[{
                        "source": PROV_GEOJSON,
                        "type": "line",
                        "color": "black",
                        "line": {"width": 0.8}
                    }]
                ),
                margin=dict(r=0, t=60, l=0, b=50),
                height=600
            )

            st.plotly_chart(fig_map, use_container_width=True)
            st.divider()

            # === 6. Grafik Timeseries ===
            st.subheader("Grafik Rata-rata Tahunan Per Dekade")

            # Fungsi kategorisasi untuk suhu (sama, tapi interpretasi berbeda)
            def categorize_anomaly(value):
                if np.isnan(value) or value == 0:
                    return "No Data"
                elif value < 85:
                    return "Lebih Dingin (<85%)"
                elif value <= 115:
                    return "Normal (85–115%)"
                else:
                    return "Lebih Panas (>115%)"

            metadata_path = "data/metadata-new.xlsx"
            use_station = False
            if os.path.exists(metadata_path):
                metadata = get_dekadal_metadata(metadata_path)
                use_station = st.toggle("Tampilkan grafik per stasiun", key="tahunan_tas3")

            if not use_station:
                if mode == "Rata-rata Tahunan":
                    ts_vals = np.nanmean(da_vals, axis=(1, 2))
                    ylabel = "Suhu Udara (°C/tahun)"
                    bar_color = "#386DBB" 
                    y_range = [20, 30]

                    fig_ts = px.bar(x=years, y=ts_vals, labels={"x": "Tahun", "y": ylabel})
                    fig_ts.update_traces(marker_color=bar_color, texttemplate='%{y:.1f}°C', textposition='outside')
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=y_range, fixedrange=True),
                        margin=dict(r=0, t=80, l=0, b=50),
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

                else:  # <<< MODE PERBANDINGAN (NASIONAL) — DIPERBARUI
                    ratios = []
                    for i in range(da_vals.shape[0]):
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore")
                            r = (da_vals[i] / da_ref_mean) * 100
                        ratios.append(np.nanmean(r))
                    ts_vals = np.array(ratios)
                    ylabel = "Persentase terhadap Normal (%)"

                    categories = [categorize_anomaly(v) for v in ts_vals]
                    color_map = {
                        "Lebih Dingin (<85%)": "#2E75B6",     # Biru untuk dingin
                        "Normal (85–115%)": "#ffffbf",       # Netral
                        "Lebih Panas (>115%)": "#d73027",    # Merah untuk panas
                        "No Data": "#cccccc"
                    }

                    fig_ts = px.bar(
                        x=years,
                        y=ts_vals,
                        color=categories,
                        color_discrete_map=color_map,
                        labels={"x": "Tahun", "y": ylabel},
                        text=ts_vals
                    )
                    fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                    fig_ts.add_hline(y=85, line_dash="dot", line_color="gray")
                    fig_ts.add_hline(y=115, line_dash="dot", line_color="gray")
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=[50, 150], fixedrange=True),
                        legend=dict(
                            orientation="h",
                            yanchor="top",
                            y=-0.2,
                            xanchor="center",
                            x=0.5,
                            title_text=""
                        ),
                        margin=dict(r=0, t=80, l=0, b=50),
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

            else:
                station_list = metadata["Stasiun"].dropna().unique().tolist()
                if not station_list:
                    st.error("Tidak ada stasiun dalam metadata.")
                else:
                    selected_station = st.selectbox("Pilih Stasiun", station_list, key="tahunan_tas4")
                    row = metadata[metadata["Stasiun"] == selected_station].iloc[0]
                    st_lat, st_lon = row["Lat"], row["Lon"]
                    st.info(f"**Koordinat:** {st_lat:.3f}, {st_lon:.3f}")

                    lat_idx, lon_idx = find_nearest_grid_index(tuple(lat), tuple(lon), st_lat, st_lon)
                    ts_vals = da_vals[:, lat_idx, lon_idx]

                    if mode == "Rata-rata Tahunan":
                        plot_vals = ts_vals
                        ylabel = "Suhu Udara (°C/tahun)"
                        bar_color = "#386DBB" 
                        y_range = [20, 30]

                        fig_ts = px.bar(x=years, y=plot_vals, labels={"x": "Tahun", "y": ylabel})
                        fig_ts.update_traces(marker_color=bar_color, texttemplate='%{y:.1f}°C', textposition='outside')
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=y_range, fixedrange=True),
                            margin=dict(r=0, t=80, l=0, b=50),
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

                    else:  # <<< MODE PERBANDINGAN (PER STASIUN) — DIPERBARUI
                        norm_val = da_ref_mean[lat_idx, lon_idx]
                        if np.isnan(norm_val) or norm_val == 0:
                            st.warning("Nilai normal tidak valid di stasiun ini.")
                            plot_vals = np.full_like(ts_vals, np.nan)
                        else:
                            plot_vals = (ts_vals / norm_val) * 100
                        ylabel = "Persentase terhadap Normal (%)"

                        categories = [categorize_anomaly(v) for v in plot_vals]
                        color_map = {
                            "Lebih Dingin (<85%)": "#2E75B6",
                            "Normal (85–115%)": "#ffffbf",
                            "Lebih Panas (>115%)": "#d73027",
                            "No Data": "#cccccc"
                        }

                        fig_ts = px.bar(
                            x=years,
                            y=plot_vals,
                            color=categories,
                            color_discrete_map=color_map,
                            labels={"x": "Tahun", "y": ylabel},
                            text=plot_vals
                        )
                        fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                        fig_ts.add_hline(y=85, line_dash="dot", line_color="gray")
                        fig_ts.add_hline(y=115, line_dash="dot", line_color="gray")
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=[50, 150], fixedrange=True),
                            legend=dict(
                                orientation="h",
                                yanchor="top",
                                y=-0.2,
                                xanchor="center",
                                x=0.5,
                                title_text=""
                            ),
                            margin=dict(r=0, t=80, l=0, b=50),
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

        elif active_suhu == "Prediksi Bulanan":
            warnings.filterwarnings("ignore")
            # ==============================================
            # CACHE: Load dataset per file path (xr.Dataset is not serializable)
            # ==============================================
            @st.cache_resource
            def load_dataset_cached(file_path):
                return xr.open_dataset(file_path, decode_times=True)
            
            def convert_time_index(da):
                if isinstance(da.time.values[0], cftime.DatetimeNoLeap) or \
                isinstance(da.time.values[0], cftime.Datetime360Day) or \
                isinstance(da.time.values[0], cftime.DatetimeJulian) or \
                isinstance(da.time.values[0], cftime.DatetimeProlepticGregorian):

                    return pd.to_datetime([t.isoformat() for t in da.time.values])

                else:
                    return pd.to_datetime(da.time.values)

            # ==============================================
            # CACHE: Preprocess data per (file, bulan, dekade)
            # Returns lightweight numpy arrays + metadata
            # ==============================================
            @st.cache_data
            def get_processed_monthly_data(file_path, selected_month, dec_start, dec_end):
                ds = load_dataset_cached(file_path)
                if "quantile_mapping" not in ds:
                    raise ValueError("Variabel 'quantile_mapping' tidak ditemukan.")
                
                da = ds["quantile_mapping"] - 273 # (time, lat, lon)
                # time_dt = pd.to_datetime(da.time.values)
                time_dt = convert_time_index(da)
                years_all = np.array([t.year for t in time_dt])
                months_all = np.array([t.month for t in time_dt])

                # Filter: dekade + bulan
                mask = (years_all >= dec_start) & (years_all <= dec_end) & (months_all == selected_month)
                time_idx = np.where(mask)[0]

                if len(time_idx) == 0:
                    return None

                # Ekstrak data untuk periode + bulan
                da_vals = da.isel(time=time_idx).values  # (T, lat, lon) → numpy
                years_in_period = years_all[time_idx]

                # Hitung normal 1991–2020 (untuk bulan yang sama)
                ref_mask = (years_all >= 1991) & (years_all <= 2020) & (months_all == selected_month)
                if np.any(ref_mask):
                    da_ref_vals = da.isel(time=np.where(ref_mask)[0]).mean(dim="time").values
                else:
                    da_ref_vals = da.mean(dim="time").values  # fallback

                lat = ds.lat.values
                lon = ds.lon.values

                return {
                    "da_vals": da_vals,               # (T, lat, lon)
                    "years": years_in_period,         # (T,)
                    "da_ref_mean": da_ref_vals,       # (lat, lon)
                    "lat": lat,
                    "lon": lon,
                    "n_years": len(years_in_period)
                }

            # ==============================================
            # CACHE: Nearest grid index for station
            # ==============================================
            @st.cache_data
            def find_nearest_grid_index(lat_arr, lon_arr, target_lat, target_lon):
                lat_arr = np.asarray(lat_arr)
                lon_arr = np.asarray(lon_arr)
                lat_idx = int(np.argmin(np.abs(lat_arr - target_lat)))
                lon_idx = int(np.argmin(np.abs(lon_arr - target_lon)))
                return lat_idx, lon_idx

            # ==============================================
            # MAIN APP
            # ==============================================
            st.title("Prediksi Suhu Udara Bulanan Per Dekade")
            with st.expander("Definisi:"):
                st.info("Berisi informasi prediksi suhu udara bulanan menggunakan data GCM HadGEM3 dari dari Project DCPP CMIP6. " \
                "Setiap data DCPP memiliki sebuah initial time dan memiliki 10 tahun panjang data dari initial time tersebut. " \
                "Panjang data selama 10 tahun tersebut biasa disebut lead time, sebagai contoh tahun 1971 untuk lead time 1 " \
                "diakses dari data initial time tahun 1970 (s1970) atau setahun sebelumnya, atau contoh lain tahun 2000 " \
                "untuk lead time 5 diakses dari data initial time s1995 atau 5 tahun sebelumnya.")

            # === 0. Cek folder dan file ===
            data_folder = "data/dcpp/bulanan_new/tas/"
            if not os.path.isdir(data_folder):
                st.error("Folder tidak ditemukan.")
                st.stop()

            files = sorted(glob.glob(os.path.join(data_folder, "*.nc")))
            if not files:
                st.warning("Tidak ada file .nc dalam folder ini.")
                st.stop()

            # === 0b. Load shapefile (Simplified & Cached GeoJSON) ===
            PROV_GEOJSON = get_prov_geojson()

            # === 1. Pilih Lead Time ===
            lead_times = []
            file_lt_map = {}
            for f in files:
                match = re.search(r"lt-(\d+)_", os.path.basename(f))
                if match:
                    lt = int(match.group(1))
                    lead_times.append(lt)
                    file_lt_map[lt] = f

            if not lead_times:
                st.error("Tidak ada lead time valid di nama file.")
                st.stop()

            selected_lt = st.select_slider("🕒 Pilih Lead Time:", sorted(set(lead_times)), key='lt1')
            file_path = file_lt_map[selected_lt]

            # === 2. Pilih Periode Dekade ===
            base_decades = [(y, y + 9) for y in range(1971, 2021, 10)] + [(2021, 2030)]
            years_all_full = np.arange(1961, 2022)  # sesuai data 1961–2021
            final_decades = []
            for s, e in base_decades:
                n = len([y for y in years_all_full if s <= y <= e])
                if n > 0:
                    final_decades.append((s, e, n))

            decade_labels = [f"{s}–{e}" for s, e, _ in final_decades]
            selected_periode = st.selectbox("Periode Dekade", decade_labels, key='decade1')
            idx = decade_labels.index(selected_periode)
            dec_start, dec_end, _ = final_decades[idx]

            # === 3. Pilih Bulan ===
            bulan_nama = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
                        "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
            selected_month = st.selectbox(
                "📅 Pilih Bulan",
                list(range(1, 13)),
                format_func=lambda x: f"{x}. {bulan_nama[x-1]}",
                key='bulan1'
            )

            # === 4. Load & Process Data (CACHED!) ===
            data_result = get_processed_monthly_data(file_path, selected_month, dec_start, dec_end)

            if data_result is None:
                st.error(f"Tidak ada data untuk bulan {bulan_nama[selected_month-1]} dalam periode {dec_start}–{dec_end}.")
                st.stop()

            da_vals = data_result["da_vals"]          # (T, lat, lon)
            years = data_result["years"]
            da_ref_mean = data_result["da_ref_mean"]  # (lat, lon)
            lat = data_result["lat"]
            lon = data_result["lon"]
            n_years = data_result["n_years"]

            # Warning jika <10 tahun
            if n_years < 10:
                tahun_str = ", ".join(map(str, sorted(years)))
                st.warning(
                    f"Periode {dec_start}–{dec_end} pada lead time {selected_lt} hanya memiliki {n_years} tahun data "
                    f"untuk bulan ini: {tahun_str}."
                )

            # Hitung rata-rata dekade
            da_dec_mean = np.nanmean(da_vals, axis=0)  # (lat, lon)

            # Hitung rasio terhadap normal
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                da_ratio = (da_dec_mean / da_ref_mean) * 100

            # === 5. Mode Peta ===
            mode = st.selectbox(
                "🗺️ Pilihan Peta:",
                ["Rata-rata Bulanan", "Perbandingan terhadap Normal 1991–2020"],
                key='mode1'
            )

            bulan_str = bulan_nama[selected_month - 1]
            if mode == "Rata-rata Bulanan":
                plot_data = da_dec_mean
                title = f"Rata-rata Suhu Udara Bulan {bulan_str} periode {dec_start}–{dec_end}"
                cmap_use = "RdBu_r"
                cbar_label = "Suhu Udara (°C/bulan)"
                cmin, cmax = 22, 28
            else:
                plot_data = da_ratio
                title = f"Perbandingan Suhu Udara Bulan {bulan_str} {selected_periode} terhadap Normal (1991–2020)"
                cmap_use = "RdYlGn"
                cbar_label = "Persentase (%)"
                cmin, cmax = 85, 115

            # === 6. Peta ===
            Lon2d, Lat2d = np.meshgrid(lon, lat)
            val_flat = plot_data.ravel()
            lat_flat = Lat2d.ravel()
            lon_flat = Lon2d.ravel()

            valid = np.isfinite(val_flat)
            lat_valid = lat_flat[valid]
            lon_valid = lon_flat[valid]
            val_valid = val_flat[valid]

            fig_map = go.Figure()
            fig_map.add_trace(go.Scattermapbox(
                lat=lat_valid,
                lon=lon_valid,
                mode='markers',
                marker=dict(
                    size=6.5,
                    color=val_valid,
                    colorscale=cmap_use,
                    cmin=cmin,
                    cmax=cmax,
                    colorbar=dict(title=cbar_label, orientation='h', x=0.5, y=-0.15, len=0.9, thickness=15)
                ),
                customdata=val_valid,
                hovertemplate=f"Lat: %{{lat:.2f}}<br>Lon: %{{lon:.2f}}<br>{cbar_label}: %{{customdata:.1f}}<extra></extra>"
            ))

            fig_map.update_layout(
                title=dict(text=title, x=0.5, y=0.98, xanchor="center", font=dict(size=18)),
                mapbox=dict(
                    style="open-street-map",
                    center=dict(lat=-2, lon=118),
                    zoom=3.9,
                    layers=[{
                        "source": PROV_GEOJSON,
                        "type": "line",
                        "color": "black",
                        "line": {"width": 0.8}
                    }]
                ),
                margin=dict(r=0, t=60, l=0, b=50),
                height=600
            )

            st.plotly_chart(fig_map, use_container_width=True)
            st.divider()

            # === 7. Grafik Timeseries ===
            st.subheader("Grafik Rata-rata Bulanan Per Dekade")

            # Fungsi kategorisasi untuk suhu udara (persentase terhadap normal)
            def categorize_anomaly(value):
                if np.isnan(value) or value == 0:
                    return "No Data"
                elif value < 85:
                    return "Lebih Dingin (<85%)"
                elif value <= 115:
                    return "Normal (85–115%)"
                else:
                    return "Lebih Panas (>115%)"

            metadata_path = "data/metadata-new.xlsx"
            use_station = False
            if os.path.exists(metadata_path):
                metadata = get_dekadal_metadata(metadata_path)
                use_station = st.toggle("Tampilkan grafik per stasiun", key='station_toggle1')

            if not use_station:
                # Rata-rata nasional
                if mode == "Rata-rata Bulanan":
                    ts_vals = np.nanmean(da_vals, axis=(1, 2))
                    ylabel = "Suhu Udara (°C/bulan)"
                    bar_color = "#386DBB"  # Biru muda untuk suhu absolut
                    y_range = [20, 32]

                    fig_ts = px.bar(x=years, y=ts_vals, labels={"x": "Tahun", "y": ylabel})
                    fig_ts.update_traces(marker_color=bar_color, texttemplate='%{y:.1f}°C', textposition='outside')
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=y_range, fixedrange=True),
                        margin=dict(r=0, t=80, l=0, b=50),
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

                else:  # <<< MODE PERBANDINGAN — DIPERBARUI
                    ratios = []
                    for i in range(da_vals.shape[0]):
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore")
                            r = (da_vals[i] / da_ref_mean) * 100
                        ratios.append(np.nanmean(r))
                    ts_vals = np.array(ratios)
                    ylabel = "Persentase terhadap Normal (%)"

                    # Kategorisasi
                    categories = [categorize_anomaly(v) for v in ts_vals]
                    color_map = {
                        "Lebih Dingin (<85%)": "#2E75B6",     # biru
                        "Normal (85–115%)": "#ffffbf",        # krem/netral
                        "Lebih Panas (>115%)": "#d73027",     # merah
                        "No Data": "#cccccc"
                    }

                    fig_ts = px.bar(
                        x=years,
                        y=ts_vals,
                        color=categories,
                        color_discrete_map=color_map,
                        labels={"x": "Tahun", "y": ylabel},
                        text=ts_vals
                    )
                    fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                    fig_ts.add_hline(y=85, line_dash="dot", line_color="gray")
                    fig_ts.add_hline(y=115, line_dash="dot", line_color="gray")
                    fig_ts.update_layout(
                        title=dict(
                            text=f"{title} (Rata-rata Wilayah Indonesia)",
                            x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                        height=500,
                        xaxis=dict(tickmode="linear", dtick=1),
                        yaxis=dict(range=[50, 150], fixedrange=True),
                        legend=dict(
                            orientation="h",
                            yanchor="top",
                            y=-0.2,
                            xanchor="center",
                            x=0.5,
                            title_text=""
                        ),
                        margin=dict(r=0, t=80, l=0, b=50),
                    )
                    st.plotly_chart(fig_ts, use_container_width=True)

            else:
                station_list = metadata["Stasiun"].dropna().unique().tolist()
                if not station_list:
                    st.error("Tidak ada stasiun dalam metadata.")
                else:
                    selected_station = st.selectbox("Pilih Stasiun", station_list, key='station_select')
                    row = metadata[metadata["Stasiun"] == selected_station].iloc[0]
                    st_lat, st_lon = row["Lat"], row["Lon"]
                    st.info(f"**Koordinat:** {st_lat:.3f}, {st_lon:.3f}")

                    lat_idx, lon_idx = find_nearest_grid_index(tuple(lat), tuple(lon), st_lat, st_lon)
                    ts_vals = da_vals[:, lat_idx, lon_idx]

                    if mode == "Rata-rata Bulanan":
                        plot_vals = ts_vals
                        ylabel = "Suhu Udara (°C/bulan)"
                        bar_color = "#386DBB"
                        y_range = [20, 32]

                        fig_ts = px.bar(x=years, y=plot_vals, labels={"x": "Tahun", "y": ylabel})
                        fig_ts.update_traces(marker_color=bar_color, texttemplate='%{y:.1f}°C', textposition='outside')
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=y_range, fixedrange=True),
                            margin=dict(r=0, t=80, l=0, b=50),
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

                    else:  # <<< MODE PER STASIUN — DIPERBARUI
                        norm_val = da_ref_mean[lat_idx, lon_idx]
                        if np.isnan(norm_val) or norm_val == 0:
                            st.warning("Nilai normal tidak valid di stasiun ini.")
                            plot_vals = np.full_like(ts_vals, np.nan)
                        else:
                            plot_vals = (ts_vals / norm_val) * 100
                        ylabel = "Persentase terhadap Normal (%)"

                        categories = [categorize_anomaly(v) for v in plot_vals]
                        color_map = {
                            "Lebih Dingin (<85%)": "#2E75B6",
                            "Normal (85–115%)": "#ffffbf",
                            "Lebih Panas (>115%)": "#d73027",
                            "No Data": "#cccccc"
                        }

                        fig_ts = px.bar(
                            x=years,
                            y=plot_vals,
                            color=categories,
                            color_discrete_map=color_map,
                            labels={"x": "Tahun", "y": ylabel},
                            text=plot_vals
                        )
                        fig_ts.update_traces(texttemplate='%{text:.1f}%', textposition='outside')
                        fig_ts.add_hline(y=85, line_dash="dot", line_color="gray")
                        fig_ts.add_hline(y=115, line_dash="dot", line_color="gray")
                        fig_ts.update_layout(
                            title=dict(
                                text=f"{title}<br>Stasiun: {selected_station}",
                                x=0.5, y=0.95, xanchor="center", font=dict(size=18)),
                            height=500,
                            xaxis=dict(tickmode="linear", dtick=1),
                            yaxis=dict(range=[50, 150], fixedrange=True),
                            legend=dict(
                                orientation="h",
                                yanchor="top",
                                y=-0.2,
                                xanchor="center",
                                x=0.5,
                                title_text=""
                            ),
                            margin=dict(r=0, t=80, l=0, b=50),
                        )
                        fig_ts.update_xaxes(type='category')
                        st.plotly_chart(fig_ts, use_container_width=True)

    def display_Laut():
        """Submenu: Prediksi Suhu Muka Laut 10 Tahunan"""
        active_laut = st.radio("Pilih Indeks Laut:", ["ENSO", "IOD"], horizontal=True, key="dekadal_laut_tab")
        if active_laut == "ENSO":
            # =========================================================
            # Judul
            # =========================================================
            st.title("Prediksi ENSO Per Dekade")
            st.info("Berisi informasi prediksi ENSO (El Nino Southern Oscilation) berdasarkan nilai ONI di wilayah NINO3.4" \
            " menggunakan data GCM EC-Earth dari Project DCPP CMIP6.")

            # =========================================================
            # Load OISST Niño3.4 Climatology + Time Series (time, month)
            # =========================================================
            @st.cache_data
            def load_oisst():
                ds = xr.open_dataset("data/oni/oisst_monthly_enso_1981_2010.nc")

                # 1. Ambil level 0
                sst = ds["sst"].isel(zlev=0)

                # 2. Slice Niño 3.4
                n34 = sst.sel(lat=slice(-5, 5), lon=slice(190, 240))

                # 3. Mean area
                n34_mean = n34.mean(dim=("lat", "lon"))

                # 4. Climatology 1991–2020
                clim = (
                    n34_mean
                    .sel(time=slice("1981", "2010"))
                    .groupby("time.month")
                    .mean()
                )

                return clim
            
            # =========================================================
            # Load ONI NASA / observasi
            # =========================================================
            @st.cache_data
            def load_oni_observasi():
                df = pd.read_excel("data/oni/nilai_ONI_Observasi.xlsx")

                # Mapping season → middle month
                season_map = {
                    "DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4,
                    "AMJ": 5, "MJJ": 6, "JJA": 7, "JAS": 8,
                    "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12
                }

                records = []

                for _, row in df.iterrows():
                    year = int(row["Year"])
                    for season, month in season_map.items():
                        value = row[season]
                        if pd.isna(value):
                            continue
                        # tanggal pakai hari 15 supaya aman
                        date = pd.to_datetime(f"{year}-{month:02d}-15")
                        records.append([date, value])

                df2 = pd.DataFrame(records, columns=["Tanggal", "ONI"])
                df2 = df2.sort_values("Tanggal").set_index("Tanggal")
                return df2

            # ===========================================================
            # Hitung ONI untuk DATA MODEL (historis atau proyeksi)
            # ===========================================================
            def compute_oni_model(sst_model, clim_oisst):
                """
                sst_model   : 3D tos(time, lat, lon)
                clim_oisst  : 12-value climatology OISST for Nino3.4
                """

                # 1. Ambil area mean Niño 3.4
                sst_n34 = sst_model.sel(
                    latitude=slice(-5,5),
                    longitude=slice(190,240)
                ).mean(dim=["latitude","longitude"])

                # 2. Hitung anomaly berdasarkan bulan
                anom = sst_n34.groupby("time.month") - clim_oisst

                # 3. Rolling 3 bulan
                oni = anom.rolling(time=3, center=True).mean()

                return oni

            # =========================================================
            # 2. Load ONI Historis (1985–2024)
            # =========================================================
            # =========================================================
            # Model historis (hanya ConvLSTM2D)
            # =========================================================

            show_obs = st.toggle("Tampilkan ONI Observasi", value=False)

            # File fixed
            hist_file = "data/oni/EC-Earth_historis_ConvLSTM2D.nc"

            # Load data dengan cache agar tidak membaca & mendecode NetCDF berulang kali
            @st.cache_data
            def load_hist_oni_cached(file_path):
                ds = xr.open_dataset(file_path)
                ds = xr.decode_cf(ds)
                sst = ds["tos"].load()
                clim = load_oisst()
                oni = compute_oni_model(sst, clim)
                df = oni.to_dataframe(name="ONI").dropna()
                if not df.empty:
                    df.index = pd.to_datetime(df.index)
                    df["Event"] = "Neutral"
                    df.loc[df["ONI"] > 0.5, "Event"] = "El Niño"
                    df.loc[df["ONI"] < -0.5, "Event"] = "La Niña"
                return df

            oni_hist_df = load_hist_oni_cached(hist_file)
            if oni_hist_df.empty:
                st.error("Data historis ONI kosong! Cek data OISST atau EC-Earth_historis.nc.")
                st.stop()

            # =========================================================
            # 3. Fungsi Plot ENSO
            # =========================================================
            def create_enso_plot(df, title_text="ENSO Index (ONI)"):

                fig = go.Figure()

                # positif
                df_pos = df.copy()
                df_pos.loc[df_pos["ONI"] < 0, "ONI"] = 0

                # negatif
                df_neg = df.copy()
                df_neg.loc[df_neg["ONI"] > 0, "ONI"] = 0

                if show_obs:
                    df_obs = load_oni_observasi()
                    df_obs = df_obs[(df_obs.index >= "1985-01-01") & (df_obs.index <= "2024-12-31")]

                    fig.add_trace(go.Scatter(
                        x=df_obs.index,
                        y=df_obs["ONI"],
                        mode="lines",
                        line=dict(width=1, color="black"),
                        name="ONI Observasi",
                        visible=True
                    ))

                fig.add_trace(go.Scatter(
                    x=df.index, y=df_pos["ONI"],
                    fill='tozeroy', fillcolor='rgba(255,80,80,0.6)',
                    line=dict(color='rgba(255,80,80,0.8)'),
                    name="El Niño"
                ))

                fig.add_trace(go.Scatter(
                    x=df.index, y=df_neg["ONI"],
                    fill='tozeroy', fillcolor='rgba(80,80,255,0.6)',
                    line=dict(color='rgba(80,80,255,0.8)'),
                    name="La Niña"
                ))

                fig.update_layout(
                    title=dict(
                        text=title_text,
                        x=0.5,              # posisi horizontal (0 = kiri, 0.5 = tengah, 1 = kanan)
                        xanchor="center",
                        yanchor="top",
                        font=dict(
                            size=20,        # ukuran font title
                            family="Arial", # opsional
                            color="black",  # opsional
                        )),
                    xaxis_title="Tahun",
                    yaxis_title="ONI (°C)",
                    hovermode="x unified",
                    template="plotly_white",
                    height=500,
                    legend=dict(
                        orientation="h",          # horizontal
                        yanchor="top",
                        y=-0.2,                  # posisi vertikal (negatif = di bawah plot)
                        xanchor="center",
                        x=0.5                    # posisi horizontal (tengah)
                    ),
                    margin=dict(r=0, t=60, l=0, b=50),
                )

                return fig
            
            # =========================================================
            # OUTPUT HISTORIS
            # =========================================================
            fig_hist = create_enso_plot(oni_hist_df, f"Grafik Kejadian ENSO berdasarkan nilai ONI periode 1985–2024")
            st.plotly_chart(fig_hist, use_container_width=True)
            st.divider()

            # =========================================================
            # 4. Load Proyeksi (CNN-LSTM / ConvLSTM2D)
            # =========================================================
            def load_projection(initial_year):

                pattern = f"data/oni/EC-Earth_{initial_year}_ConvLSTM2D.nc"
                file_list = glob.glob(pattern)

                if len(file_list) == 0:
                    return None

                ds = xr.open_dataset(file_list[0])
                ds = xr.decode_cf(ds)

                sst = ds["tos"].load()

                clim_oisst = load_oisst()
                oni_proj = compute_oni_model(sst, clim_oisst)

                df = oni_proj.to_dataframe(name="ONI").dropna()
                if df.empty:
                    st.warning(f"Tidak ada data ONI untuk proyeksi {initial_year}")
                    return None

                df.index = pd.to_datetime(df.index)

                df["Event"] = "Neutral"
                df.loc[df["ONI"] > 0.5, "Event"] = "El Niño"
                df.loc[df["ONI"] < -0.5, "Event"] = "La Niña"

                return df

            # =========================================================
            # 5. Plot Proyeksi (Dropdown)
            # =========================================================
            def create_projection_plot():

                # Selectbox di Streamlit
                initial_choice = st.selectbox(
                    "Pilih Tahun Initial (berisi 10 tahun ke depan)",
                    [2019, 2020],
                    index=0
                )

                # Load data sesuai kombinasi
                df_proj = load_projection(initial_choice)

                fig = go.Figure()

                if df_proj is None:
                    st.warning(f"Tidak ada data ONI untuk {initial_choice}")
                    return fig

                # Warna positif
                df_pos = df_proj.copy()
                df_pos.loc[df_pos["ONI"] < 0, "ONI"] = 0

                # Warna negatif
                df_neg = df_proj.copy()
                df_neg.loc[df_neg["ONI"] > 0, "ONI"] = 0

                # Plot ENSO positif
                fig.add_trace(go.Scatter(
                    x=df_pos.index, y=df_pos["ONI"],
                    fill='tozeroy', fillcolor='rgba(255,80,80,0.6)',
                    line=dict(color='rgba(255,80,80,0.8)'),
                    name="El Niño"
                ))

                # Plot ENSO negatif
                fig.add_trace(go.Scatter(
                    x=df_neg.index, y=df_neg["ONI"],
                    fill='tozeroy', fillcolor='rgba(80,80,255,0.6)',
                    line=dict(color='rgba(80,80,255,0.8)'),
                    name="La Niña"
                ))

                fig.update_layout(
                    title=dict(
                        text=f"Prediksi ENSO berdasarkan nilai ONI untuk Initial {initial_choice}",
                        x=0.5,              # posisi horizontal (0 = kiri, 0.5 = tengah, 1 = kanan)
                        xanchor="center",
                        yanchor="top",
                        font=dict(
                            size=20,        # ukuran font title
                            family="Arial", # opsional
                            color="black",  # opsional
                        )),
                    xaxis_title="Tahun",
                    yaxis_title="ONI (°C)",
                    hovermode="x unified",
                    template="plotly_white",
                    height=500,
                    legend=dict(
                        orientation="h",
                        yanchor="top",
                        y=-0.2,
                        xanchor="center",
                        x=0.5
                    ),
                    margin=dict(r=0, t=60, l=0, b=50),
                )

                return fig

            # =========================================================
            # OUTPUT
            # =========================================================
            fig_proj = create_projection_plot()
            st.plotly_chart(fig_proj, use_container_width=True)

        elif active_laut == "IOD":
            # =========================================================
            # Judul
            # =========================================================
            st.title("Prediksi IOD Per Dekade")
            st.info("Berisi informasi prediksi IOD (Indian Dipole Mode) berdasarkan nilai IODMI (Indian Ocean Dipole Mode Index) di wilayah Western Indian Ocean (WTIO)" \
            " dan Southeastern Tropical Indian Ocean (SETIO) menggunakan data GCM EC-Earth dari Project DCPP CMIP6.")

            # =========================================================
            # Load OISST Niño3.4 Climatology + Time Series (time, month)
            # =========================================================
            @st.cache_data
            def load_oisst():
                ds = xr.open_dataset("data/oni/oisst_monthly_iod_1981_2024.nc")
                sst = ds["sst"].isel(zlev=0)

                # --- 1. Ambil WTIO dan SETIO ---
                wtio = sst.sel(lat=slice(-10, 10), lon=slice(50, 70)).mean(["lat", "lon"])
                setio = sst.sel(lat=slice(-10, 0), lon=slice(90, 110)).mean(["lat", "lon"])

                # st.write("WTIO sample stats:", float(wtio.mean().values), float(wtio.std().values), wtio.min().values, wtio.max().values)
                # st.write("SETIO sample stats:", float(setio.mean().values), float(setio.std().values), setio.min().values, setio.max().values)

                # --- 2. Climatology per bulan (baseline 1982–2010 atau seluruh periode) ---
                clim_wtio = wtio.groupby("time.month").mean("time")
                clim_setio = setio.groupby("time.month").mean("time")

                # --- 3. Hitung anomaly ---
                wtio_anom = wtio.groupby("time.month") - clim_wtio
                setio_anom = setio.groupby("time.month") - clim_setio

                # --- 4. Hitung DMI OISST ---
                dmi_obs = wtio_anom - setio_anom

                return clim_wtio, clim_setio, dmi_obs
            
            # =========================================================
            # Load ONI NASA / observasi
            # =========================================================
            @st.cache_data
            def load_iod_observasi():
                df = pd.read_excel("data/oni/nilai_IOD_Observasi.xlsx")

                # Mapping season → middle month
                season_map = {
                    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4,
                    "May": 5, "Jun": 6, "Jul": 7, "Aug": 8,
                    "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12
                }

                records = []

                for _, row in df.iterrows():
                    year = int(row["Year"])
                    for season, month in season_map.items():
                        value = row[season]
                        if pd.isna(value):
                            continue
                        # tanggal pakai hari 15 supaya aman
                        date = pd.to_datetime(f"{year}-{month:02d}-15")
                        records.append([date, value])

                df2 = pd.DataFrame(records, columns=["Tanggal", "DMI"])
                df2 = df2.sort_values("Tanggal").set_index("Tanggal")
                return df2

            # =========================================================
            # Hitung IOD (DMI) untuk DATA MODEL
            # =========================================================
            def compute_iod_model(sst_model, clim_wtio_oisst, clim_setio_oisst):
                """
                Delta bias-correction then compute DMI.
                sst_model: DataArray tos(time, lat, lon) of the model (loaded)
                clim_wtio_oisst, clim_setio_oisst: 12-month OISST climatologies (1D arrays indexed by month)
                """
                # 1) model climatology per-region (monthly) — gunakan same region aggregation order
                wtio_model = sst_model.sel(latitude=slice(-15,15), longitude=slice(40,120)).sel(longitude=slice(50,70)).mean(dim=['latitude','longitude'])
                # Above is illustrative; better compute region mean directly:
                wtio_model_area = sst_model.sel(latitude=slice(-10,10), longitude=slice(50,70)).mean(dim=['latitude','longitude'])
                setio_model_area = sst_model.sel(latitude=slice(-10,0), longitude=slice(90,110)).mean(dim=['latitude','longitude'])

                # model monthly climatology for each region
                clim_wtio_model = wtio_model_area.groupby('time.month').mean('time')
                clim_setio_model = setio_model_area.groupby('time.month').mean('time')

                # Now compute adjusted anomalies: sst_model_region - clim_model + clim_oisst
                # We'll compute region-level adjusted time series directly:
                # get monthly anomalies of model region relative to model climatology
                wtio_model_anom = wtio_model_area.groupby('time.month') - clim_wtio_model
                setio_model_anom = setio_model_area.groupby('time.month') - clim_setio_model

                # add OISST climatology (so baseline becomes OISST)
                # ensure clim_oisst are aligned by month index 1..12
                wtio_adj = wtio_model_anom + clim_wtio_oisst
                setio_adj = setio_model_anom + clim_setio_oisst

                # now compute anomalies relative to OISST baseline (optional) OR directly DMI:
                # compute monthly anomalies relative to OISST baseline:
                wtio_adj_anom = wtio_adj.groupby('time.month') - clim_wtio_oisst
                setio_adj_anom = setio_adj.groupby('time.month') - clim_setio_oisst

                dmi = wtio_adj_anom - setio_adj_anom

                # pastikan koordinat time tetap valid datetime
                if "time" in sst_model.coords:
                    dmi = dmi.assign_coords(time=sst_model["time"])
                else:
                    raise ValueError("Model tidak punya koordinat time valid")

                return dmi

            # =========================================================
            # 2. Load ONI Historis (1985–2024)
            # =========================================================
            # =========================================================
            # SELECTBOX MODEL UNTUK GRAFIK HISTORIS
            # =========================================================

            # Mapping file per model
            hist_file = "data/oni/EC-Earth_historis_iod_ConvLSTM2D.nc"

            show_obs = st.toggle("Tampilkan DMI Observasi", value=False, key="dmi2")

            # Load data historis IOD dengan cache agar cepat di server
            @st.cache_data
            def load_hist_iod_cached(file_path):
                ds = xr.open_dataset(file_path)
                ds = xr.decode_cf(ds)
                sst = ds["tos"].load()
                clim_wtio, clim_setio, _ = load_oisst()
                iod = compute_iod_model(sst, clim_wtio, clim_setio)
                df = iod.to_dataframe(name="DMI")
                if isinstance(df.index, pd.MultiIndex):
                    df.index = df.index.get_level_values("time")
                df = df[~df.index.duplicated(keep="first")]
                df.index = pd.to_datetime(df.index, errors="coerce")
                df = df.dropna()
                return df

            iod_hist_df = load_hist_iod_cached(hist_file)

            # ======================
            # 2. Resample bulanan
            # ======================
            iod_hist_df = (
                iod_hist_df
                .resample("MS")   # awal bulan → lebih bersih untuk time-series iklim
                .mean()
            )

            # ======================
            # 3. Tambahkan fase
            # ======================
            iod_hist_df["Phase"] = "Neutral"
            iod_hist_df.loc[iod_hist_df["DMI"] > 0.4, "Phase"] = "Positive IOD"
            iod_hist_df.loc[iod_hist_df["DMI"] < -0.4, "Phase"] = "Negative IOD"

            # ========================================================
            # 3. Fungsi Plot IOD
            # =========================================================
            def create_iod_plot(df, title_text="IOD Indeks (IODMI)"):

                fig = go.Figure()

                # Pastikan df_proj sudah sorted dan index datetime
                df = df.sort_index()

                # positif
                df_pos = df.copy()
                df_pos.loc[df_pos["DMI"] < 0, "DMI"] = 0

                # negatif
                df_neg = df.copy()
                df_neg.loc[df_neg["DMI"] > 0, "DMI"] = 0

                if show_obs:
                    df_obs = load_iod_observasi()
                    df_obs = df_obs[(df_obs.index >= "1985-01-01") & (df_obs.index <= "2024-12-31")]

                    fig.add_trace(go.Scatter(
                        x=df_obs.index,
                        y=df_obs["DMI"],
                        mode="lines",
                        line=dict(width=1, color="black"),
                        name="DMI Observasi",
                        visible=True
                    ))

                fig.add_trace(go.Scatter(
                    x=df.index, y=df_pos["DMI"],
                    fill='tozeroy',
                    fillcolor='rgba(255,80,80,0.6)',
                    line=dict(color='rgba(255,80,80,0.8)', shape='spline'),
                    name="IOD Positif"
                ))

                fig.add_trace(go.Scatter(
                    x=df.index, y=df_neg["DMI"],
                    fill='tozeroy',
                    fillcolor='rgba(80,80,255,0.6)',
                    line=dict(color='rgba(80,80,255,0.8)', shape='spline'),
                    name="IOD Negatif"
                ))

                fig.update_layout(
                    title=dict(
                        text=title_text,
                        x=0.5,              # posisi horizontal (0 = kiri, 0.5 = tengah, 1 = kanan)
                        xanchor="center",
                        yanchor="top",
                        font=dict(
                            size=20,        # ukuran font title
                            family="Arial", # opsional
                            color="black",  # opsional
                        )),
                    xaxis_title="Tahun",
                    yaxis_title="DMI (°C)",
                    hovermode="x unified",
                    template="plotly_white",
                    height=500,
                    legend=dict(
                        orientation="h",          # horizontal
                        yanchor="top",
                        y=-0.2,                  # posisi vertikal (negatif = di bawah plot)
                        xanchor="center",
                        x=0.5                    # posisi horizontal (tengah)
                    ),
                    margin=dict(r=0, t=60, l=0, b=50),
                )

                return fig
            
            # =========================================================
            # OUTPUT HISTORIS
            # =========================================================
            fig_hist = create_iod_plot(iod_hist_df, f"Grafik Kejadian IOD berdasarkan nilai Dipole Mode Indeks periode 1985–2024")
            st.plotly_chart(fig_hist, use_container_width=True)
            st.divider()

            # =========================================================
            # 4. Load Proyeksi (CNN-LSTM / ConvLSTM2D)
            # =========================================================
            def load_projection(initial_year):

                pattern = f"data/oni/EC-Earth_{initial_year}_iod_ConvLSTM2D.nc"
                file_list = glob.glob(pattern)

                if len(file_list) == 0:
                    return None

                ds = xr.open_dataset(file_list[0])
                ds = xr.decode_cf(ds)

                sst = ds["tos"].load()

                # load reference baseline dari OISST
                clim_wtio, clim_setio, dmi_obs = load_oisst()

                # Hitung IOD dari model historis
                iod_proj = compute_iod_model(sst, clim_wtio, clim_setio)

                iod_proj_df = iod_proj.to_dataframe(name="DMI").dropna()

                # ======================
                # 1. Bersihkan indeks
                # ======================

                # Pastikan index = time
                if isinstance(iod_proj_df.index, pd.MultiIndex):
                    iod_proj_df.index = iod_proj_df.index.get_level_values("time")

                # Hapus duplikat timestamp
                iod_proj_df = iod_proj_df[~iod_proj_df.index.duplicated(keep="first")]

                # Pastikan index datetime
                iod_proj_df.index = pd.to_datetime(iod_proj_df.index, errors="coerce")

                # Hilangkan baris yang gagal dikonversi atau NaN
                iod_proj_df = iod_proj_df.dropna()

                # ======================
                # 2. Resample bulanan
                # ======================
                iod_proj_df = (
                    iod_proj_df
                    .resample("MS")   # awal bulan → lebih bersih untuk time-series iklim
                    .mean()
                )

                # ======================
                # 3. Tambahkan fase
                # ======================
                iod_proj_df["Phase"] = "Neutral"
                iod_proj_df.loc[iod_proj_df["DMI"] > 0.4, "Phase"] = "Positive IOD"
                iod_proj_df.loc[iod_proj_df["DMI"] < -0.4, "Phase"] = "Negative IOD"

                return iod_proj_df

            # =========================================================
            # 5. Plot Proyeksi (Dropdown)
            # =========================================================
            def create_projection_plot():

                # Selectbox di Streamlit
                initial_choice = st.selectbox(
                    "Pilih Tahun Initial (berisi 10 tahun ke depan)",
                    [2019, 2020],
                    index=0, key="dmi3"
                )

                # Load data sesuai kombinasi
                df_proj = load_projection(initial_choice)

                fig = go.Figure()

                if df_proj is None:
                    st.warning(f"Tidak ada data DMI untuk {initial_choice}")
                    return fig
                
                # Pastikan df_proj sudah sorted dan index datetime
                df_proj = df_proj.sort_index()

                # Warna positif
                df_pos = df_proj.copy()
                df_pos.loc[df_pos["DMI"] < 0, "DMI"] = 0

                # Warna negatif
                df_neg = df_proj.copy()
                df_neg.loc[df_neg["DMI"] > 0, "DMI"] = 0

                # Plot ENSO positif
                fig.add_trace(go.Scatter(
                    x=df_proj.index, y=df_pos["DMI"],
                    fill='tozeroy',
                    fillcolor='rgba(255,80,80,0.6)',
                    line=dict(color='rgba(255,80,80,0.8)', shape='spline'),
                    name="IOD Positif"
                ))

                fig.add_trace(go.Scatter(
                    x=df_proj.index, y=df_neg["DMI"],
                    fill='tozeroy',
                    fillcolor='rgba(80,80,255,0.6)',
                    line=dict(color='rgba(80,80,255,0.8)', shape='spline'),
                    name="IOD Negatif"
                ))

                fig.update_layout(
                    title=dict(
                        text=f"Prediksi IOD berdasarkan nilai Dipole Mode Indeks dari Initial {initial_choice}",
                        x=0.5,              # posisi horizontal (0 = kiri, 0.5 = tengah, 1 = kanan)
                        xanchor="center",
                        yanchor="top",
                        font=dict(
                            size=20,        # ukuran font title
                            family="Arial", # opsional
                            color="black",  # opsional
                        )),
                    xaxis_title="Tahun",
                    yaxis_title="DMI (°C)",
                    hovermode="x unified",
                    template="plotly_white",
                    height=500,
                    legend=dict(
                        orientation="h",
                        yanchor="top",
                        y=-0.2,
                        xanchor="center",
                        x=0.5
                    ),
                    margin=dict(r=0, t=60, l=0, b=50),
                )

                return fig

            # =========================================================
            # OUTPUT
            # =========================================================
            fig_proj = create_projection_plot()
            st.plotly_chart(fig_proj, use_container_width=True)

    # option menu pada sidebar
    with st.sidebar:
        selected_option = option_menu("Prediksi 10 Tahunan", ["Curah Hujan", "Suhu Udara", "ENSO dan IOD"], 
            icons=['cloud-rain-fill', 'thermometer-high', 'water'], 
            menu_icon="cast", default_index=0, orientation="vertical",
            styles={
                "container": {"padding": "0!important", "background-color": "#fafafa"},  # {"padding": "0", "margin-top": "0px"} Menghapus padding dan menambah margin atas
                "icon": {"color": "black", "font-size": "20px"}, 
                "nav-link": {"font-size": "12px", "text-align": "left", "margin": "0", "--hover-color": "#ededed"},
                "nav-link-selected": {"background-color": "#029118"},  # Menyesuaikan tampilan opsi yang dipilih
                "menu-title": {"font-size": "16px", "font-weight": "bold"},
            })

    # display yg muncul apabila memilih menu sesuai definisi menu
    if selected_option == "Curah Hujan":
        display_Hujan()
    elif selected_option == "Suhu Udara":
        display_Suhu()
    elif selected_option == "ENSO dan IOD":
        display_Laut()

    # membuat narasi dalam keterangan
    with st.expander(":blue-background[Keterangan:]"):
        st.caption(('''
                    Peta dan grafik per dekade diatas dihasilkan dari data 3 GCM (Global Climate Model) project DCPP (Decadal Climate Prediction Project) CMIP6
                    yaitu mode EC-Earth, CMCC, dan HadGEM3. Kemudian dilakukan evaluasi dan bias koreksi berdasarkan data referensi; untuk parameter curah hujan
                    menggunakan referensi CHIRPSv3 Climate Hazards Group di University of California Santa Barbara (UCSB), 
                    parameter suhu udara menggunakan referensi ERA5 dari European Centre for Medium-Range Weather Forecasts (ECMWF) dan
                    untuk parameter suhu muka laut menggunakan referensi OISST dari National Oceanic and Atmospheric Administration (NOAA).'''))
        st.caption(('''
                    Proses bias koreksi untuk GCM parameter curah hujan dan suhu udara dilakukan dengan metode Empirical Quantile Mapping (EQM) yang merupakan salah satu dari metode
                    Statistical Downscaling untuk melakukan koreksi bias dan peningkatan resolusi GCM berdasarkan resolusi data referensi.
                    Sementara untuk GCM parameter suhu muka laut dilakukan dengan pendekatan AI, menggunakan metode CNN (Convolutional Neural Networks)
                    dan LSTM (Long Short-Term Memory) untuk melakukan koreksi bias dan downscaling sesuai data referensi dari OISST NOAA.'''))
        st.caption(('''
                    Hasil menunjukkan bahwa model dengan nilai evaluasi yang baik (nilai error paling rendah) adalah model GCM EC-Earth untuk
                    parameter curah hujan dan suhu muka laut, dan model GCM HadGEM3.
                    kemudian model GCM terpilih yang telah terkoreksi dan dilakukan peningkatan resolusi ditampilkan pada peta dan grafik di atas.'''))

    # tombol logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')

else:
    st.stop()