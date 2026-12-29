import os
import streamlit as st
import pandas as pd
import xarray as xr
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from streamlit_option_menu import option_menu
from auth import authenticate, check_expiry

# Set layout
st.set_page_config(
    page_title="Dashboard Perubahan Iklim",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded"
)
st.logo('media/logo-new-ok.png')  # logo pada sidebar
# st.logo('data/logo-new-ok.png') # logo pada sidebar

# Membaca file CSS
if os.path.exists("data/style_new.css"):
    with open("data/style_new.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# Form login
authenticator, name = authenticate()

if authenticator:
    check_expiry()
    st.write(f'Halo *{name}*, Selamat Datang')
    logout_placeholder = st.sidebar.empty()

    # ==========================================
    # CACHING DATA RINGAN & LAZY (MTIME + SESSION)
    # ==========================================
    def _file_mtime(path):
        try:
            return os.path.getmtime(path) if os.path.exists(path) else 0
        except Exception:
            return 0

    def _resolve_nc_path(file_path):
        file_path = file_path.replace("\\", "/")
        if os.path.exists(file_path):
            return file_path
        filename = os.path.basename(file_path)
        candidate_paths = [
            os.path.join("output", "CMIP5_masked_new", filename).replace("\\", "/"),
            os.path.join("data", "CMIP5_masked_new", filename).replace("\\", "/"),
            os.path.join("data", "CMIP5_masked", filename).replace("\\", "/"),
            f"/streamlit/output/CMIP5_masked_new/{filename}",
            f"/streamlit/data/CMIP5_masked_new/{filename}",
            os.path.join("data", "CMIP5", filename).replace("\\", "/"),
            f"/streamlit/data/CMIP5/{filename}",
        ]
        for p in candidate_paths:
            if os.path.exists(p):
                return p
        return None

    @st.cache_data
    def _load_nc_arrays(resolved_path, var_name="value", time_idx=None, mtime=0):
        """Membaca array numpy langsung dari NetCDF lalu menutup file (aman & cepat)."""
        try:
            with xr.open_dataset(resolved_path) as ds:
                lat = ds.coords['lat'].values if 'lat' in ds.coords else ds['lat'].values
                lon = ds.coords['lon'].values if 'lon' in ds.coords else ds['lon'].values
                da = ds[var_name]
                if time_idx is not None and 'time' in da.dims:
                    da = da.isel(time=time_idx) if len(da['time']) > 1 else da.isel(time=0)
                elif 'time' in da.dims and time_idx is None:
                    da = da.isel(time=0)
                var = np.array(da.values, copy=True)
            return lat, lon, var
        except Exception as e:
            st.error(f"Gagal membaca file NetCDF {resolved_path}: {e}")
            return None

    def load_nc_arrays(file_path, var_name="value", time_idx=None):
        resolved = _resolve_nc_path(file_path)
        if not resolved:
            filename = os.path.basename(file_path.replace("\\", "/"))
            st.warning(f"⚠️ File data `{filename}` tidak ditemukan.")
            return None
        mtime = _file_mtime(resolved)
        return _load_nc_arrays(resolved, var_name=var_name, time_idx=time_idx, mtime=mtime)

    @st.cache_data
    def _load_excel_sheet_cached(file_path, sheet_name=None, mtime=0):
        if os.path.exists(file_path):
            try:
                if sheet_name is not None:
                    return pd.read_excel(file_path, sheet_name=sheet_name)
                return pd.read_excel(file_path)
            except Exception as e:
                st.error(f"Gagal membaca file Excel {file_path}: {e}")
                return None
        return None

    def load_excel_sheet(file_path, sheet_name=None):
        mtime = _file_mtime(file_path)
        s_key = f"pro_xl_{file_path}_{sheet_name}_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = _load_excel_sheet_cached(file_path, sheet_name=sheet_name, mtime=mtime)
        return st.session_state[s_key]

    # ==========================================
    # SHARED MAP RENDERER (Vektor & Responsif)
    # ==========================================
    def render_map_scatter(lat, lon, var, title, unit="%", colorscale="RdBu", reverse_default=False, key_prefix=""):
        """Merender scatter mapbox Plotly dengan vektorisasi numpy cepat."""
        if var.ndim == 2:
            lon_grid, lat_grid = np.meshgrid(lon, lat)
        else:
            lat_grid, lon_grid = lat, lon

        valid_mask = (~np.isnan(var)) & (var != 0)
        if not np.any(valid_mask):
            st.warning("Tidak ada data valid untuk ditampilkan pada wilayah ini.")
            return

        lat_valid = lat_grid[valid_mask].flatten()
        lon_valid = lon_grid[valid_mask].flatten()
        var_valid = var[valid_mask].flatten()

        min_val = float(np.nanmin(var_valid))
        max_val = float(np.nanmax(var_valid))
        if not np.isfinite(max_val):
            max_val = 100.0

        col1, col2, col3 = st.columns([0.2, 0.4, 0.4])
        with col1:
            st.write("")
            st.write("")
            reverse = st.toggle("Balik Warna Legend", value=reverse_default, key=f"{key_prefix}_rev")
        with col2:
            step_val = 0.5 if abs(min_val) > 5 else 0.1
            bar1 = st.number_input('Rentang Awal Legend', value=round(min_val, 2), step=step_val, key=f"{key_prefix}_b1")
        with col3:
            step_val = 0.5 if abs(max_val) > 5 else 0.1
            bar2 = st.number_input('Rentang Akhir Legend', value=round(max_val, 2), step=step_val, key=f"{key_prefix}_b2")

        actual_colorscale = (colorscale + '_r') if reverse else colorscale

        fig_map = go.Figure()
        fig_map.add_trace(go.Scattermapbox(
            lat=lat_valid,
            lon=lon_valid,
            mode='markers',
            marker=go.scattermapbox.Marker(
                size=5,
                color=var_valid,
                colorscale=actual_colorscale,
                cmin=bar1,
                cmax=bar2,
                colorbar=dict(
                    title=f'Proyeksi Perubahan ({unit})',
                    titlefont=dict(size=16),
                    tickfont=dict(size=14),
                    orientation='h',
                    x=0.5,
                    y=-0.15,
                    len=0.9,
                    thickness=15,
                )
            ),
            customdata=var_valid,
            hovertemplate="<b>Lat:</b> %{lat:.2f}<br><b>Lon:</b> %{lon:.2f}<br><b>Proyeksi Perubahan:</b> %{customdata:.2f} " + unit + "<extra></extra>",
            showlegend=False
        ))

        fig_map.update_layout(
            mapbox=dict(
                style="open-street-map",
                center={"lat": -2, "lon": 118},
                zoom=3.8,
            ),
            height=600,
            title={'text': title, 'x': 0.5, 'y': 0.95, 'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 22}},
            autosize=True,
            margin={"r": 0, "t": 80, "l": 0, "b": 0}
        )
        st.plotly_chart(fig_map, use_container_width=True)

    # ==========================================
    # MODUL CMIP5 (CURAH HUJAN)
    # ==========================================
    def display_PROCH():
        st.header("Proyeksi Curah Hujan di Indonesia")
        active_tab = st.radio("Pilih Periode:", ["Tahunan", "Musiman", "Bulanan"], horizontal=True, key="cmip5_ch_tab")

        # DATASET MAPPING CMIP5 TAHUNAN
        annual_map = {
            'CDD (Hari Kering Berturut-turut)-RCP45': ("data/CMIP5_masked_new/data-rcp45-CDD-annual-deltapercent.nc", "Indeks Hari Kering Beruturut-turut Tahunan Skenario RCP45"),
            'CDD (Hari Kering Berturut-turut)-RCP85': ("data/CMIP5_masked_new/data-rcp85-CDD-annual-deltapercent.nc", "Indeks Hari Kering Beruturut-turut Tahunan Skenario RCP85"),
            'CWD (Hari Basah Berturut-turut)-RCP45': ("data/CMIP5_masked_new/data-rcp45-CWD-annual-deltapercent.nc", "Indeks Hari Basah Berturut-turut Tahunan Skenario RCP45"),
            'CWD (Hari Basah Berturut-turut)-RCP85': ("data/CMIP5_masked_new/data-rcp85-CWD-annual-deltapercent.nc", "Indeks Hari Basah Berturut-turut Tahunan Skenario RCP85"),
            'PRCPTOT (Total Curah Hujan)-RCP45': ("data/CMIP5_masked_new/data-rcp45-PRCPTOT-annual-deltapercent.nc", "Indeks Total Curah Hujan Tahunan Skenario RCP45"),
            'PRCPTOT (Total Curah Hujan)-RCP85': ("data/CMIP5_masked_new/data-rcp85-PRCPTOT-annual-deltapercent.nc", "Indeks Total Curah Hujan Tahunan Skenario RCP85"),
            'R50mm (Jumlah Hari Saat Curah Hujan 50mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R50mm-annual-deltapercent.nc", "Indeks Jumlah Hari dalam Setahun Saat Curah Hujan 50mm Skenario RCP45"),
            'R50mm (Jumlah Hari Saat Curah Hujan 50mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R50mm-annual-deltapercent.nc", "Indeks Jumlah Hari dalam Setahun Saat Curah Hujan 50mm Skenario RCP85"),
            'R100mm (Jumlah Hari Saat Curah Hujan 100mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R100mm-annual-deltapercent.nc", "Indeks Jumlah Hari dalam Setahun Saat Curah Hujan 100mm Skenario RCP45"),
            'R100mm (Jumlah Hari Saat Curah Hujan 100mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R100mm-annual-deltapercent.nc", "Indeks Jumlah Hari dalam Setahun Saat Curah Hujan 100mm Skenario RCP85"),
            'R150mm (Jumlah Hari Saat Curah Hujan 150mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R150mm-annual-deltapercent.nc", "Indeks Jumlah Hari dalam Setahun Saat Curah Hujan 150mm Skenario RCP45"),
            'R150mm (Jumlah Hari Saat Curah Hujan 150mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R150mm-annual-deltapercent.nc", "Indeks Jumlah Hari dalam Setahun Saat Curah Hujan 150mm Skenario RCP85"),
            'Rx1day (Jumlah Maksimum Curah Hujan Sehari)-RCP45': ("data/CMIP5_masked_new/data-rcp45-Rx1day-annual-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan Sehari dalam Setahun Skenario RCP45"),
            'Rx1day (Jumlah Maksimum Curah Hujan Sehari)-RCP85': ("data/CMIP5_masked_new/data-rcp85-Rx1day-annual-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan Sehari dalam Setahun Skenario RCP85"),
            'Rx5day (Jumlah Maksimum Curah Hujan 5 hari)-RCP45': ("data/CMIP5_masked_new/data-rcp45-Rx5day-annual-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan 5 Hari dalam Setahun Skenario RCP45"),
            'Rx5day (Jumlah Maksimum Curah Hujan 5 hari)-RCP85': ("data/CMIP5_masked_new/data-rcp85-Rx5day-annual-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan 5 Hari dalam Setahun Skenario RCP85"),
            'SDII (Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan)-RCP45': ("data/CMIP5_masked_new/data-rcp45-SDII-annual-deltapercent.nc", "Indeks Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan Setahun Skenario RCP45"),
            'SDII (Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan)-RCP85': ("data/CMIP5_masked_new/data-rcp85-SDII-annual-deltapercent.nc", "Indeks Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan Setahun Skenario RCP85"),
        }

        # DATASET MAPPING CMIP5 MUSIMAN
        seasonal_map = {
            'CDD (Hari Kering Berturut-turut)-RCP45': ("data/CMIP5_masked_new/data-rcp45-CDD-seasonal-deltapercent.nc", "Indeks Hari Kering Beruturut-turut"),
            'CDD (Hari Kering Berturut-turut)-RCP85': ("data/CMIP5_masked_new/data-rcp85-CDD-seasonal-deltapercent.nc", "Indeks Hari Kering Beruturut-turut"),
            'CWD (Hari Basah Berturut-turut)-RCP45': ("data/CMIP5_masked_new/data-rcp45-CWD-seasonal-deltapercent.nc", "Indeks Hari Basah Berturut-turut"),
            'CWD (Hari Basah Berturut-turut)-RCP85': ("data/CMIP5_masked_new/data-rcp85-CWD-seasonal-deltapercent.nc", "Indeks Hari Basah Berturut-turut"),
            'PRCPTOT (Total Curah Hujan)-RCP45': ("data/CMIP5_masked_new/data-rcp45-PRCPTOT-seasonal-deltapercent.nc", "Indeks Total Curah Hujan"),
            'PRCPTOT (Total Curah Hujan)-RCP85': ("data/CMIP5_masked_new/data-rcp85-PRCPTOT-seasonal-deltapercent.nc", "Indeks Total Curah Hujan"),
            'R50mm (Jumlah Hari Saat Curah Hujan 50mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R50mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Saat Curah Hujan 50mm"),
            'R50mm (Jumlah Hari Saat Curah Hujan 50mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R50mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Saat Curah Hujan 50mm"),
            'R100mm (Jumlah Hari Saat Curah Hujan 100mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R100mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Saat Curah Hujan 100mm"),
            'R100mm (Jumlah Hari Saat Curah Hujan 100mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R100mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Saat Curah Hujan 100mm"),
            'R150mm (Jumlah Hari Saat Curah Hujan 150mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R150mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Saat Curah Hujan 150mm"),
            'R150mm (Jumlah Hari Saat Curah Hujan 150mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R150mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Saat Curah Hujan 150mm"),
            'Rx1day (Jumlah Maksimum Curah Hujan Satu Hari)-RCP45': ("data/CMIP5_masked_new/data-rcp45-Rx1day-seasonal-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan Sehari"),
            'Rx1day (Jumlah Maksimum Curah Hujan Satu Hari)-RCP85': ("data/CMIP5_masked_new/data-rcp85-Rx1day-seasonal-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan Sehari"),
            'Rx5day (Jumlah Maksimum Curah Hujan 5 Hari)-RCP45': ("data/CMIP5_masked_new/data-rcp45-Rx5day-seasonal-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan 5 Hari"),
            'Rx5day (Jumlah Maksimum Curah Hujan 5 Hari)-RCP85': ("data/CMIP5_masked_new/data-rcp85-Rx5day-seasonal-deltapercent.nc", "Indeks Jumlah Maksimum Curah Hujan 5 Hari"),
            'SDII (Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan)-RCP45': ("data/CMIP5_masked_new/data-rcp45-SDII-seasonal-deltapercent.nc", "Indeks SDII"),
            'SDII (Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan)-RCP85': ("data/CMIP5_masked_new/data-rcp85-SDII-seasonal-deltapercent.nc", "Indeks SDII"),
            'R00mm (Jumlah Hari Kering)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R00mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Kering"),
            'R00mm (Jumlah Hari Kering)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R00mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Kering"),
            'R01mm (Jumlah Hari Basah)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R01mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Basah"),
            'R01mm (Jumlah Hari Basah)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R01mm-seasonal-deltapercent.nc", "Indeks Jumlah Hari Basah"),
            'R50mm_R01mm (Jumlah Hari Saat Curah Hujan 50mm per 01mm)-RCP45': ("data/CMIP5_masked_new/data-rcp45-R50mm_per_R01mm-seasonal-deltapercent.nc", "Indeks R50mm per R01mm"),
            'R50mm_R01mm (Jumlah Hari Saat Curah Hujan 50mm per 01mm)-RCP85': ("data/CMIP5_masked_new/data-rcp85-R50mm_per_R01mm-seasonal-deltapercent.nc", "Indeks R50mm per R01mm"),
        }
        season_names = ['Desember-Januari-Februari', 'Maret-April-Mei', 'Juni-Juli-Agustus', 'September-Oktober-November']

        # DATASET MAPPING CMIP5 BULANAN
        monthly_map = {
            'PRCPTOT (Total Curah Hujan)-RCP45': ("data/CMIP5_masked_new/data-rcp45-PRCPTOT-monthly-deltapercent.nc", "Indeks Total Curah Hujan"),
            'PRCPTOT (Total Curah Hujan)-RCP85': ("data/CMIP5_masked_new/data-rcp85-PRCPTOT-monthly-deltapercent.nc", "Indeks Total Curah Hujan"),
        }
        month_names = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember']

        if active_tab == "Tahunan":
            option = st.selectbox('Pilih Dataset', list(annual_map.keys()), key="cmip5_ch_annual")
            nc_file, name = annual_map[option]
            nc_data = load_nc_arrays(nc_file, var_name='value', time_idx=0)

            if nc_data is not None:
                lat, lon, var = nc_data
                title = f'Proyeksi Perubahan {name} Periode Tahun 2020-2049<br>Terhadap Periode 1976-2005'
                render_map_scatter(lat, lon, var, title, unit="%", colorscale='RdBu', key_prefix="cmip5_ch_ann")

            # Keterangan
            with st.expander(":blue-background[Keterangan :]"):
                st.caption('**RCP (Representative Concentration Pathway)** adalah skenario konsentrasi gas rumah kaca.')
                st.caption('**RCP45 :** Upaya moderat dalam mengurangi emisi.')
                st.caption('**RCP85 :** Skenario emisi sangat tinggi tanpa mitigasi signifikan.')

            # Tabel Stasiun
            df_table = load_excel_sheet("data/cmip5_ch_annual.xlsx")
            if df_table is not None:
                filtered_df = df_table.dropna(subset=['Value'])
                col1, col2 = st.columns(2)
                with col1:
                    selected_stasiun = st.selectbox('Pilih Lokasi', filtered_df['Nama Stasiun'].unique(), key='stasiun_ch_ann')
                with col2:
                    selected_parameter = st.selectbox('Pilih Parameter', filtered_df['nama file'].unique(), key='param_ch_ann')

                selected_row = filtered_df[(filtered_df['nama file'] == selected_parameter) & (filtered_df['Nama Stasiun'] == selected_stasiun)]
                st.write(f"<b>Proyeksi Perubahan di {selected_stasiun} Periode 2020-2049 Terhadap Periode 1976-2005</b>", unsafe_allow_html=True)
                st.dataframe(selected_row, column_order=("Nama Stasiun", "Latitude", "Longitude", "nama file", "Value"), hide_index=True)

        elif active_tab == "Musiman":
            col1, col2 = st.columns(2)
            with col1:
                option = st.selectbox('Pilih Dataset', list(seasonal_map.keys()), key="cmip5_ch_seas")
            with col2:
                selected_season = st.selectbox('Pilih Periode Musim', season_names, key="season_ch")

            nc_file, name = seasonal_map[option]
            musim_index = season_names.index(selected_season)
            nc_data = load_nc_arrays(nc_file, var_name='value', time_idx=musim_index)

            if nc_data is not None:
                lat, lon, var = nc_data
                title = f'Proyeksi Perubahan {name} Musim {selected_season}<br>Periode 2020-2049 Terhadap 1976-2005'
                render_map_scatter(lat, lon, var, title, unit="%", colorscale='RdBu', key_prefix="cmip5_ch_seas_map")

            # Bar Chart Stasiun Musiman
            df_table_seas = load_excel_sheet("data/cmip5_ch_seasonal.xlsx")
            if df_table_seas is not None:
                stations = df_table_seas['Nama Stasiun'].dropna().unique()
                parameters = df_table_seas['nama file'].dropna().unique()
                col_s1, col_s2 = st.columns(2)
                with col_s1:
                    selected_stasiun = st.selectbox('Pilih Lokasi', stations, key='stasiun_ch_seas')
                with col_s2:
                    selected_parameter = st.selectbox('Pilih Parameter', parameters, key='param_ch_seas')

                station_df = df_table_seas[(df_table_seas['nama file'] == selected_parameter) & (df_table_seas['Nama Stasiun'] == selected_stasiun)].copy()
                musim_cols = [c for c in ['DJF', 'MAM', 'JJA', 'SON'] if c in df_table_seas.columns]
                station_long_df = pd.melt(station_df, id_vars=['Nama Stasiun', 'Latitude', 'Longitude', 'nama file'], value_vars=musim_cols, var_name='Musim', value_name='CH')

                fig_seas = px.bar(station_long_df, x='Musim', y='CH', labels={'CH': 'Proyeksi Perubahan (%)', 'Musim': 'Musim'}, color='CH')
                fig_seas.update_traces(hovertemplate="<b>Periode Musim:</b> %{x}<br><b>Proyeksi Perubahan (%):</b> %{y:.2f} mm<extra></extra>", marker_color='darkred')
                fig_seas.update_layout(
                    title={'text': f"Proyeksi Perubahan {selected_parameter}<br>Periode 2020-2049 Terhadap Periode 1976-2005 di {selected_stasiun}", 'x': 0.5, 'y': 0.95, 'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 20}},
                    xaxis=dict(tickfont=dict(size=14), titlefont=dict(size=16)),
                    yaxis=dict(tickfont=dict(size=14), titlefont=dict(size=16)),
                    height=500,
                    margin={"r": 0, "t": 80, "l": 0, "b": 0}
                )
                st.plotly_chart(fig_seas, use_container_width=True)
                with st.expander(":blue-background[Keterangan :]"):
                    st.caption('**DJF** adalah periode musim Desember-Januari-Februari.')
                    st.caption('**MAM** adalah periode musim Maret-April-Mei.')
                    st.caption('**JJA** adalah periode musim Juni-Juli-Agustus.')
                    st.caption('**SON** adalah periode musim September-Oktober-November.')

        elif active_tab == "Bulanan":
            col1, col2 = st.columns(2)
            with col1:
                option = st.selectbox('Pilih Dataset', list(monthly_map.keys()), key="cmip5_ch_mon")
            with col2:
                selected_month = st.selectbox('Pilih Bulan', month_names, key="month_ch")

            nc_file, name = monthly_map[option]
            bulan_index = month_names.index(selected_month)
            nc_data = load_nc_arrays(nc_file, var_name='value', time_idx=bulan_index)

            if nc_data is not None:
                lat, lon, var = nc_data
                title = f'Proyeksi Perubahan {name} Bulan {selected_month}<br>Periode 2020-2049 Terhadap 1976-2005'
                render_map_scatter(lat, lon, var, title, unit="%", colorscale='RdBu', key_prefix="cmip5_ch_mon_map")

            # Bar Chart Stasiun Bulanan
            df_table_mon = load_excel_sheet("data/cmip5_ch_monthly.xlsx")
            if df_table_mon is not None:
                stations = df_table_mon['Nama Stasiun'].dropna().unique()
                parameters = df_table_mon['nama file'].dropna().unique()
                col_m1, col_m2 = st.columns(2)
                with col_m1:
                    selected_stasiun = st.selectbox('Pilih Lokasi', stations, key='stasiun_ch_mon')
                with col_m2:
                    selected_parameter = st.selectbox('Pilih Parameter', parameters, key='param_ch_mon')

                station_df = df_table_mon[(df_table_mon['nama file'] == selected_parameter) & (df_table_mon['Nama Stasiun'] == selected_stasiun)].copy()
                month_cols = df_table_mon.columns[4:]
                station_long_df = pd.melt(station_df, id_vars=['Nama Stasiun', 'Latitude', 'Longitude', 'nama file'], value_vars=month_cols, var_name='Bulan', value_name='CH')

                fig_mon = px.bar(station_long_df, x='Bulan', y='CH', labels={'CH': 'Proyeksi Perubahan (%)', 'Bulan': 'Bulan'}, color='CH')
                fig_mon.update_traces(hovertemplate="<b>Bulan:</b> %{x}<br><b>Proyeksi Perubahan (%):</b> %{y:.2f} mm<extra></extra>", marker_color='darkred')
                fig_mon.update_layout(
                    title={'text': f"Proyeksi Perubahan {selected_parameter} Bulanan<br>Periode 2020-2049 Terhadap Periode 1976-2005 di {selected_stasiun}", 'x': 0.5, 'y': 0.95, 'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 20}},
                    xaxis=dict(tickfont=dict(size=14), titlefont=dict(size=16)),
                    yaxis=dict(tickfont=dict(size=14), titlefont=dict(size=16)),
                    height=500,
                    margin={"r": 0, "t": 80, "l": 0, "b": 0}
                )
                st.plotly_chart(fig_mon, use_container_width=True)

    # ==========================================
    # MODUL CMIP5 (SUHU UDARA)
    # ==========================================
    def display_PROTT():
        st.header("Proyeksi Suhu Udara di Indonesia")
        suhu_map = {
            'TM (Suhu Udara Rata-Rata)-RCP45': ("data/CMIP5_masked_new/data-rcp45-TM-annual-deltaunit.nc", "Indeks Suhu Udara Rata-Rata Tahunan Skenario RCP45"),
            'TM (Suhu Udara Rata-Rata)-RCP85': ("data/CMIP5_masked_new/data-rcp85-TM-annual-deltaunit.nc", "Indeks Suhu Udara Rata-Rata Tahunan Skenario RCP85"),
            'TN (Suhu Udara Minimum)-RCP45': ("data/CMIP5_masked_new/data-rcp45-TN-annual-deltaunit.nc", "Indeks Suhu Udara Minimum Tahunan Skenario RCP45"),
            'TN (Suhu Udara Minimum)-RCP85': ("data/CMIP5_masked_new/data-rcp85-TN-annual-deltaunit.nc", "Indeks Suhu Udara Minimum Tahunan Skenario RCP85"),
            'TX (Suhu Udara Maksimum)-RCP45': ("data/CMIP5_masked_new/data-rcp45-TX-annual-deltaunit.nc", "Indeks Suhu Udara Maksimum Tahunan Skenario RCP45"),
            'TX (Suhu Udara Maksimum)-RCP85': ("data/CMIP5_masked_new/data-rcp85-TX-annual-deltaunit.nc", "Indeks Suhu Udara Maksimum Tahunan Skenario RCP85"),
            'DTR (Selisih Suhu Maksimum dan Minimum)-RCP45': ("data/CMIP5_masked_new/data-rcp45-DTR-annual-deltaunit.nc", "Indeks Selisih Suhu Maksimum dan Minimum Tahunan Skenario RCP45"),
            'DTR (Selisih Suhu Maksimum dan Minimum)-RCP85': ("data/CMIP5_masked_new/data-rcp85-DTR-annual-deltaunit.nc", "Indeks Selisih Suhu Maksimum dan Minimum Tahunan Skenario RCP85"),
        }

        option = st.selectbox('Pilih Parameter', list(suhu_map.keys()), key="masksuhutahunan")
        nc_file, name = suhu_map[option]
        nc_data = load_nc_arrays(nc_file, var_name='value', time_idx=0)

        if nc_data is not None:
            lat, lon, var = nc_data
            title = f'Proyeksi Perubahan {name} Periode Tahun 2020-2049<br>Terhadap Periode 1976-2005'
            render_map_scatter(lat, lon, var, title, unit="°C", colorscale='RdBu', key_prefix="cmip5_suhu")

        with st.expander(":blue-background[Keterangan :]"):
            st.caption('**RCP (Representative Concentration Pathway)** adalah skenario konsentrasi gas rumah kaca.')
            st.caption('**RCP45 :** Skenario moderat.')
            st.caption('**RCP85 :** Skenario emisi sangat tinggi.')

        # Tabel Stasiun Suhu
        df_table = load_excel_sheet("data/cmip5_suhu_annual.xlsx")
        if df_table is not None:
            filtered_df = df_table.dropna(subset=['Value'])
            col1, col2 = st.columns(2)
            with col1:
                selected_stasiun = st.selectbox('Pilih Lokasi', filtered_df['Nama Stasiun'].unique(), key='sta_suhu')
            with col2:
                selected_parameter = st.selectbox('Pilih Parameter', filtered_df['nama file'].unique(), key='param_suhu')

            selected_row = filtered_df[(filtered_df['nama file'] == selected_parameter) & (filtered_df['Nama Stasiun'] == selected_stasiun)]
            st.write(f"<b>Proyeksi Perubahan di {selected_stasiun} Periode 2020-2049 Terhadap Periode 1976-2005</b>", unsafe_allow_html=True)
            st.dataframe(selected_row, column_order=("Nama Stasiun", "Latitude", "Longitude", "nama file", "Value"), hide_index=True)

    # ==========================================
    # MODUL ENGINE CMIP6 NEX-GDDP (MODULAR)
    # ==========================================
    NEX_CH_DATASETS = {
        'CDD (Hari Kering Berturut-turut)': ('CDD', 'Indeks Hari Kering Beruturut-turut'),
        'CWD (Hari Basah Berturut-turut)': ('CWD', 'Indeks Hari Basah Beruturut-turut'),
        'FH50 (Fraksi Hujan diatas 50mm)': ('FH50', 'Indeks Fraksi Hujan di atas 50mm'),
        'PRCPTOT (Total Curah Hujan)': ('PRCPTOT', 'Indeks Total Curah Hujan'),
        'R50 (Jumlah Hari saat Curah Hujan diatas 50mm)': ('R50', 'Indeks Jumlah Hari dalam Setahun Saat Curah Hujan di atas 50mm'),
        'R95P (Jumlah Curah Hujan Persentil 95)': ('R95P', 'Indeks Jumlah Curah Hujan Persentil 95'),
        'R95PTOT (Perbandingan Curah Hujan Persentil 95 dengan Total Curah Hujan)': ('R95PTOT', 'Perbandingan Curah Hujan Persentil 95 dengan Total Curah Hujan'),
        'R99P (Jumlah Curah Hujan Persentil 99)': ('R99P', 'Indeks Jumlah Curah Hujan Persentil 99'),
        'R99PTOT (Perbandingan Curah Hujan Persentil 99 dengan Total Curah Hujan)': ('R99PTOT', 'Perbandingan Curah Hujan Persentil 99 dengan Total Curah Hujan'),
        'RR (Jumlah Hari Hujan)': ('RR', 'Indeks Jumlah Hari Hujan'),
        'RX1DAY (Jumlah Maksimum Curah Hujan sehari)': ('RX1DAY', 'Indeks Jumlah Maksimum Curah Hujan Sehari'),
        'RX5DAY (Jumlah Maksimum Curah Hujan 5 hari)': ('RX5DAY', 'Indeks Jumlah Maksimum Curah Hujan 5 Hari'),
        'RX7DAY (Jumlah Maksimum Curah Hujan 7 hari)': ('RX7DAY', 'Indeks Jumlah Maksimum Curah Hujan 7 Hari'),
        'RX10DAY (Jumlah Maksimum Curah Hujan 10 hari)': ('RX10DAY', 'Indeks Jumlah Maksimum Curah Hujan 10 Hari'),
        'SDII (Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan)': ('SDII', 'Indeks Jumlah Total Curah Hujan dibagi Jumlah Hari Hujan'),
    }

    NEX_TT_DATASETS = {
        'DTR (Selisih Suhu Udara Harian)': ('DTR', 'Indeks Selisih Suhu Udara Harian'),
        'ETR (Selisih Suhu Udara Ekstrim)': ('ETR', 'Indeks Selisih Suhu Udara Ekstrim'),
        'TMm (Suhu Udara Rata-Rata Absolut)': ('TMm', 'Indeks Suhu Udara Rata-Rata Absolut'),
        'TMn (Suhu Udara Rata-Rata Terkecil)': ('TMn', 'Indeks Suhu Udara Rata-Rata Terkecil'),
        'TMx (Suhu Udara Rata-Rata Terbesar)': ('TMx', 'Indeks Suhu Udara Rata-Rata Terbesar'),
        'TNm (Suhu Udara Minimum Rata-Rata)': ('TNm', 'Indeks Suhu Udara Minimum Rata-Rata'),
        'TNn(Suhu Udara Minimum Absolut)': ('TNn', 'Indeks Suhu Udara Minimum Absolut'),
        'TNx (Suhu Udara Minimum Terbesar)': ('TNx', 'Indeks Suhu Udara Minimum Terbesar'),
        'TXm (Suhu Udara Maksimum Rata-Rata)': ('TXm', 'Indeks Suhu Udara Maksimum Rata-Rata'),
        'TXn (Suhu Udara Maksimum Terkecil)': ('TXn', 'Indeks Suhu Udara Maksimum Terkecil'),
        'TXx (Suhu Udara Maksimum Absolut)': ('TXx', 'Indeks Suhu Udara Maksimum Absolut'),
    }

    SEASON_CODE_MAP = {
        "Desember-Januari-Februari": "DJF",
        "Maret-April-Mei": "MAM",
        "Juni-Juli-Agustus": "JJA",
        "September-Oktober-November": "SON"
    }

    def render_cmip6_tab(scenario, is_temp=False):
        """Merender satu skenario CMIP6 NEX-GDDP secara dinamis & efisien."""
        dataset_dict = NEX_TT_DATASETS if is_temp else NEX_CH_DATASETS
        unit = "°C" if is_temp else "%"
        key_pfx = f"{scenario}_{'temp' if is_temp else 'rain'}"

        col1, col2 = st.columns(2)
        with col1:
            periode1 = st.selectbox("Periode", ["Tahunan", "Musiman"], key=f"{key_pfx}_p1")
        with col2:
            periode2 = st.selectbox("Pilihan", ["Near Future", "Far Future"], key=f"{key_pfx}_p2")

        time_code = "year"
        musim_text = ""
        if periode1 == "Musiman":
            musim_label = st.selectbox("Musim", list(SEASON_CODE_MAP.keys()), key=f"{key_pfx}_musim")
            time_code = SEASON_CODE_MAP[musim_label]
            musim_text = f" Musim {musim_label}"

        period_code = "NEAR" if periode2 == "Near Future" else "FUTR"
        period_years = "2021-2050" if periode2 == "Near Future" else "2071-2100"

        # Pilihan Dataset
        option = st.selectbox('Pilih Dataset', list(dataset_dict.keys()), key=f"{key_pfx}_dataset")
        var_folder, param_name = dataset_dict[option]

        # Path file NetCDF dibentuk secara dinamis (Lazy-loading)
        nc_file = f"Nex-GDDP/{scenario}/{var_folder}/DELTA_{var_folder}_NEXGDDP_INDO_MEAN_{scenario}_{period_code}_{time_code}_r1i1p1f1.nc"
        nc_data = load_nc_arrays(nc_file, var_name='DELTA')

        if nc_data is not None:
            lat, lon, var = nc_data

            title = f'Proyeksi Perubahan {param_name}{musim_text}<br>Periode Tahun {period_years} Terhadap Periode 1981-2010 ({scenario})'
            render_map_scatter(lat, lon, var, title, unit=unit, colorscale='RdBu', key_prefix=f"{key_pfx}_map")
        else:
            st.info(f"File data belum tersedia untuk parameter: {option}")

        # Tabel Stasiun CMIP6
        excel_sheet = f"{scenario}-SUHU" if is_temp else f"{scenario}-CURAHHUJAN"
        df_selected = load_excel_sheet("data/ekstrak_cmip6_ok.xlsx", sheet_name=excel_sheet)

        if df_selected is not None:
            parameter_options = df_selected['Variable'].unique()
            periode_options = df_selected['Periode'].unique()

            col7, col8 = st.columns(2)
            with col7:
                selected_parameter = st.selectbox('Pilih Parameter', parameter_options, key=f"{key_pfx}_tbl_param")
            with col8:
                selected_periode = st.selectbox('Pilih Periode', periode_options, key=f"{key_pfx}_tbl_per")

            selected_row = df_selected[(df_selected['Variable'] == selected_parameter) & (df_selected['Periode'] == selected_periode)]
            name_periode = "2021-2050" if selected_periode == "NEAR" else "2071-2100"

            st.write(f"<b>Tabel Proyeksi Perubahan Parameter {selected_parameter} Periode {name_periode} Terhadap Periode 1981-2010</b>", unsafe_allow_html=True)

            styled_df = selected_row.style.background_gradient(cmap="Greens", subset=["DJF", "MAM", "JJA", "SON"])\
                                           .background_gradient(cmap="Reds", subset=["year"])
            st.dataframe(
                styled_df,
                use_container_width=True,
                column_order=("Nama Stasiun", "Latitude", "Longitude", "Variable", "Periode", "DJF", "MAM", "JJA", "SON", "year"),
                hide_index=True,
                column_config={
                    "Nama Stasiun": st.column_config.TextColumn("Nama Stasiun"),
                    "Latitude": st.column_config.NumberColumn("Lintang", format="%.2f"),
                    "Longitude": st.column_config.NumberColumn("Bujur", format="%.2f"),
                    "Variable": st.column_config.TextColumn("Parameter"),
                    "Periode": st.column_config.TextColumn("Periode"),
                    "DJF": st.column_config.NumberColumn("Des-Jan-Feb", format="%.2f"),
                    "MAM": st.column_config.NumberColumn("Mar-Apr-Mei", format="%.2f"),
                    "JJA": st.column_config.NumberColumn("Jun-Jul-Ags", format="%.2f"),
                    "SON": st.column_config.NumberColumn("Sep-Okt-Nov", format="%.2f"),
                    "year": st.column_config.NumberColumn("Tahunan", format="%.2f"),
                }
            )

    def render_cmip6_legend_info():
        """Menampilkan caption keterangan skenario SSP."""
        with st.expander(":blue-background[Keterangan Skenario SSP :]"):
            st.caption('**SSP (Shared Socioeconomic Pathways)** memproyeksikan bagaimana tren sosial-ekonomi mempengaruhi emisi dan iklim.')
            st.caption('**SSP245 :** Skenario emisi menengah (tren saat ini dengan beberapa mitigasi).')
            st.caption('**SSP370 :** Skenario emisi cukup tinggi (dunia terfragmentasi, sedikit kerja sama iklim).')
            st.caption('**SSP585 :** Skenario emisi tertinggi (ketergantungan sangat tinggi pada bahan bakar fosil).')
            st.caption('*Nilai negatif (-) menunjukkan perubahan lebih rendah dibanding baseline (1981-2010), positif (+) lebih tinggi.*')

    def display_PROCH6():
        st.header("Proyeksi Curah Hujan di Indonesia (CMIP6)")
        active_ssp = st.radio("Pilih Skenario:", ["Skenario SSP245", "Skenario SSP370", "Skenario SSP585"], horizontal=True, key="cmip6_ch_ssp_radio")
        scenario = active_ssp.replace("Skenario ", "")
        render_cmip6_tab(scenario, is_temp=False)
        render_cmip6_legend_info()

    def display_PROTT6():
        st.header("Proyeksi Suhu Udara di Indonesia (CMIP6)")
        active_ssp = st.radio("Pilih Skenario:", ["Skenario SSP245", "Skenario SSP370", "Skenario SSP585"], horizontal=True, key="cmip6_tt_ssp_radio")
        scenario = active_ssp.replace("Skenario ", "")
        render_cmip6_tab(scenario, is_temp=True)
        render_cmip6_legend_info()

    # ==========================================
    # SIDEBAR MENU NAVIGASI
    # ==========================================
    with st.sidebar:
        selected_option = option_menu(
            'Proyeksi Perubahan Iklim',
            ["Proyeksi Curah Hujan CMIP5", "Proyeksi Suhu Udara CMIP5", "Proyeksi Curah Hujan CMIP6", "Proyeksi Suhu Udara CMIP6"],
            icons=["globe-central-south-asia", "globe-asia-australia", "globe-central-south-asia", "globe-asia-australia"],
            menu_icon="cast",
            default_index=0,
            orientation="vertical",
            styles={
                "container": {"padding": "0!important", "background-color": "#fafafa"},
                "icon": {"color": "black", "font-size": "20px"},
                "nav-link": {"font-size": "12px", "text-align": "left", "margin": "0px", "--hover-color": "#ededed"},
                "nav-link-selected": {"background-color": "#029118"},
                "menu-title": {"font-size": "16px", "font-weight": "bold"},
            }
        )

    # Routing tampilan
    if selected_option == "Proyeksi Curah Hujan CMIP5":
        display_PROCH()
    elif selected_option == "Proyeksi Suhu Udara CMIP5":
        display_PROTT()
    elif selected_option == "Proyeksi Curah Hujan CMIP6":
        display_PROCH6()
    elif selected_option == "Proyeksi Suhu Udara CMIP6":
        display_PROTT6()

    # Tombol logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')

else:
    st.stop()