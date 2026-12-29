import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
import os
from matplotlib.colors import to_hex
from matplotlib.colors import LinearSegmentedColormap
from streamlit_option_menu import option_menu
from auth import authenticate
from datetime import datetime, timedelta
import plotly.io as pio

# Set layout
st.set_page_config(
        page_title="Dashboard Perubahan Iklim",
        page_icon="🏠",
        layout="wide",
        initial_sidebar_state="expanded"
    )
st.logo('media/logo-new-ok.png') # logo pada sidebar menu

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

    # Lokasi file excel
    file_path = "data/Anomali-Oktober-2026.xlsx"

    # ==========================================
    # CACHING PER-SHEET + MTIME + SESSION STATE
    # ==========================================
    def _file_mtime(path):
        try:
            return os.path.getmtime(path) if os.path.exists(path) else 0
        except Exception:
            return 0

    def _resolve_anomali_path(primary_path):
        candidate_paths = [
            primary_path,
            "data/Anomali-Oktober-2026.xlsx",
            "data/Anomali-September-2026.xlsx",
            "data/Anomali-Okt2025.xlsx",
            "data/Anomali.xlsx",
            "data/Anomali-Des2025.xlsx",
            "data/Anomali-Agustus2025.xlsx",
        ]
        for p in candidate_paths:
            if os.path.exists(p):
                return p
        return primary_path

    @st.cache_data
    def load_anomali_sheet(resolved_path, sheet_name, mtime=0):
        """Memuat hanya 1 sheet yang dibutuhkan (bukan seluruh 12 sheet sekaligus)."""
        try:
            return pd.read_excel(resolved_path, sheet_name=sheet_name)
        except Exception:
            return pd.DataFrame()

    def get_excel_data(file_path, sheet_name, session_key=None):
        resolved = _resolve_anomali_path(file_path)
        mtime = _file_mtime(resolved)
        s_key = f"ind_{session_key or sheet_name}_{resolved}_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = load_anomali_sheet(resolved, sheet_name, mtime=mtime)
        return st.session_state[s_key]

    def _resolve_slope_indek_path(file_path):
        base = os.path.basename(file_path)
        candidates = [file_path, os.path.join("data", base)]
        upper = base.upper()
        if "SLOPE" in upper and "CH" in upper:
            candidates += ["data/SLOPE_CH_2025_new.xlsx", "data/SLOPE_CH_2025_ok.xlsx", "data/SLOPE_AllSTAT_CH_new.xlsx", "data/SLOPE_CH_2024.xlsx"]
        elif "SLOPE" in upper and "TEMP" in upper:
            candidates += ["data/SLOPE_TEMP_2025_new.xlsx", "data/SLOPE_TEMP_2025_ok.xlsx", "data/SLOPE_AllSTAT_TEMP_new.xlsx", "data/SLOPE_TEMP_2024.xlsx"]
        elif "INDEK" in upper and "CH" in upper:
            candidates += ["data/INDEK_CH_2025_new.xlsx", "data/INDEK_CH_2025_ok.xlsx", "data/INDEK_AllSTAT_CH_new.xlsx", "data/INDEK_CH_2024.xlsx"]
        elif "INDEK" in upper and "TEMP" in upper:
            candidates += ["data/INDEK_TEMP_2025_new.xlsx", "data/INDEK_TEMP_2025_ok.xlsx", "data/INDEK_AllSTAT_TEMP_new.xlsx", "data/INDEK_TEMP_2024.xlsx"]
        for p in candidates:
            if os.path.exists(p):
                return p
        return file_path

    @st.cache_data
    def load_excel_data1(resolved_path, mtime=0):
        """Memuat file slope/tren dengan auto-invalidate berdasarkan mtime."""
        if os.path.exists(resolved_path):
            try:
                return pd.read_excel(resolved_path)
            except Exception:
                pass
        return pd.DataFrame()

    def get_excel_data1(file_path, session_key=None):
        resolved = _resolve_slope_indek_path(file_path)
        mtime = _file_mtime(resolved)
        s_key = f"ind1_{session_key or resolved}_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = load_excel_data1(resolved, mtime=mtime)
        return st.session_state[s_key]

    # mendefinisikan menu pada halaman 2
    def display_terkini():
        # membaca excel untuk metric
        df = get_excel_data(file_path, sheet_name='Realtime', session_key="realtime")

        # Judul
        st.subheader('Suhu Udara Bulanan Terkini di Indonesia')

        # Memfilter dataframe untuk menampilkan hanya baris yang nilai 'Suhu' dan 'Anomali' lengkap
        filtered_df = df.dropna(subset=['Suhu', 'Anomali'])

        # Konversi angka dengan koma menjadi float (jika perlu)
        filtered_df[['Suhu', 'Normal', 'Anomali', 'Delta']] = filtered_df[['Suhu', 'Normal', 'Anomali', 'Delta']].replace(',', '.', regex=True).astype(float)

        # Membuat daftar tahun unik untuk opsi radio
        tahun_options = sorted(filtered_df['Tahun'].unique())

        # Membuat radio button untuk memilih tahun
        selected_tahun = st.selectbox('Pilih Tahun', tahun_options, index=len(tahun_options) - 1)

        # Filter dataframe berdasarkan tahun yang dipilih
        filtered_df_tahun = filtered_df[filtered_df['Tahun'] == selected_tahun]

        # Cek apakah ada bulan yang tersedia untuk tahun yang dipilih
        bulan_options = list(filtered_df_tahun['Bulan'].unique()) if not filtered_df_tahun.empty else []

        if len(bulan_options) == 1:  # Jika hanya ada 1 bulan, langsung tampilkan data tanpa selectbox atau slider
            selected_row = filtered_df_tahun.iloc[0]
            selected_bulan = selected_row['Bulan']
            
            # # Tampilkan hasil langsung
            # st.write(f"### Suhu Bulan {selected_bulan} {selected_tahun}: {selected_row['Suhu']}°C")
            # st.metric(label="Anomali", value=f"{selected_row['Anomali']}°C", delta=selected_row['Delta'])
            # st.write(f"Rata-rata normal: {selected_row['Normal']}°C")

        elif len(bulan_options) > 1:  # Jika ada lebih dari 1 bulan, gunakan select_slider
            selected_bulan = st.select_slider('Pilih Bulan', options=bulan_options, value=bulan_options[-1], key='slider1')
            
            selected_row = filtered_df_tahun[filtered_df_tahun['Bulan'] == selected_bulan]
            if not selected_row.empty:
                selected_row = selected_row.iloc[0]
            #     st.write(f"### Suhu Bulan {selected_bulan} {selected_tahun}: {selected_row['Suhu']}°C")
            #     st.metric(label="Anomali", value=f"{selected_row['Anomali']}°C", delta=selected_row['Delta'])
            #     st.write(f"Rata-rata normal: {selected_row['Normal']}°C")
        else:
            st.warning("Tidak ada data untuk tahun ini.")

        # Pastikan nilai-nilai ini tersedia agar tidak menyebabkan error
        temperature = selected_row['Suhu'] if 'Suhu' in selected_row else None
        delta = selected_row['Delta'] if 'Delta' in selected_row else None
        normal = selected_row['Normal'] if 'Normal' in selected_row else None
        change = selected_row['Anomali'] if 'Anomali' in selected_row else None

        if temperature is not None and normal is not None:  # Pastikan data valid sebelum menampilkan metric
            # Membuat 2 kolom
            col = st.columns((3,3), gap='medium')

            # membuat metrik / sorotan teks
            with col[0]:
                st.write("")
                st.write(f"<div style='font-size:20px; font-weight:normal; color:black;'><b>Suhu Udara Indonesia {selected_bulan} {selected_tahun}</b><br><i>serta selisihnya terhadap bulan sebelumnya</i></div>",
                        unsafe_allow_html=True)
                st.metric(label=" ", value=f"{temperature:.1f} °C", delta=f"{delta:.1f} °C", label_visibility="hidden")

            # membuat metrik / sorotan teks
            with col[1]:
                st.write("")
                st.write(f"<div style='font-size:20px; font-weight:normal; color:black;'><b>Normal Suhu Udara Indonesia {selected_bulan} 1991-2020</b><br><i>serta selisih {selected_bulan} {selected_tahun} terhadap Normalnya</i></div>",
                        unsafe_allow_html=True)
                st.metric(label=" ", value=f"{normal:.1f} °C", delta=f"{change:.1f} °C", label_visibility="hidden")

        st.divider()

        # Judul
        st.subheader('Peringkat Kondisi Suhu Udara Terkini di Stasiun Pengamatan BMKG')

        # Membaca file Excel ranking
        df3 = get_excel_data(file_path, sheet_name='Rank', session_key="rank")

        # Membuat daftar tahun unik untuk opsi selectbox
        opsi_tahun = df3['Tahun'].unique()

        # Membuat selectbox untuk memilih tahun
        selected_tahun = st.selectbox('Pilih Tahun', opsi_tahun, index=len(opsi_tahun) - 1, key="tahun_selectbox")

        # Filter dataframe berdasarkan tahun yang dipilih
        df_filtered = df3[df3['Tahun'] == selected_tahun]

        # Membuat daftar bulan unik berdasarkan tahun yang dipilih
        opsi_bulan = df_filtered['Bulan'].unique()

        # Membuat daftar indeks unik berdasarkan tahun yang dipilih
        opsi_indeks = df_filtered['Indeks'].unique()

        # membuat 2 kolom
        col = st.columns([2,2],gap='small')
        
        with col[0]:
            # Membuat selectbox untuk memilih bulan
            selected_bulan = st.selectbox('Pilih Bulan', opsi_bulan)
        with col[1]:
            # Membuat selectbox untuk memilih indeks
            selected_indeks = st.selectbox('Pilih Kondisi Suhu Udara', opsi_indeks)

        # Memilih baris tertentu dari dataframe berdasarkan tahun, bulan, dan indeks yang dipilih
        selected_df = df_filtered[(df_filtered['Bulan'] == selected_bulan) & (df_filtered['Indeks'] == selected_indeks)]

        # Menentukan min_value dan max_value berdasarkan selected_indeks
        if selected_indeks in ['Suhu Udara Rata-Rata Terbesar', 'Suhu Udara Rata-Rata Terkecil']:
            min_value = 15
            max_value = 35
        else:
            min_value = -2
            max_value = 2.5

        # membagi halaman dalam beberapa kolom
        col = st.columns([0.1,0.8,0.1], gap='small')
        with col[1]:
            st.write("")
            st.write(f"<div style='font-size:24px; font-weight:normal; color:black;'>5 Stasiun dengan {selected_indeks} Bulan {selected_bulan} {selected_tahun}</div>",
                unsafe_allow_html=True)
            st.write("")
            st.write("")
            # membuat tabel
            st.dataframe(
                selected_df,
                column_order=("Tahun", "Bulan", "WMOID", "Stasiun", "Kab/Kota", "Ranking"), # urutan kolom tabel
                hide_index=True,
                width=1000,
                height=None, 
                column_config={
                    "Tahun": st.column_config.TextColumn(
                        "Tahun",
                    ),
                    "Bulan": st.column_config.TextColumn(
                        "Bulan",
                    ),
                    "WMOID": st.column_config.TextColumn(
                        "WMOID",
                    ),
                    "Stasiun": st.column_config.TextColumn(
                        "Stasiun",
                    ),
                    "Kab/Kota": st.column_config.TextColumn(
                        "Kabupaten/Kota",
                    ),
                    "Ranking": st.column_config.ProgressColumn(
                        "Peringkat (°C)",
                        format="%.2f",
                        min_value=min_value,
                        max_value=max_value,
                    )})
            
            # membuat narasi dalam keterangan
            with st.expander(":blue-background[Keterangan :]"):
                st.caption(('''
                    **Anomali Suhu Udara Rata-Rata :**
                         *Selisih Suhu Udara Rata-Rata Bulan Terpilih dengan Normal 1991-2020.*'''))
                st.caption(('''
                    **Selisih Suhu Udara Rata-Rata :**
                         *Selisih Suhu Udara Rata-Rata Bulan Terpilih dengan Bulan Sebelumnya.*'''))

        st.divider()

        # Judul
        st.subheader('Distribusi Persentase Kondisi Suhu Udara Terkini di Stasiun BMKG') # pindah paling bawah setelah ranking

        # Membaca file Excel untuk pie chart
        df2 = get_excel_data(file_path, sheet_name='GIS', session_key="gis")

        # Membuat daftar tahun unik untuk opsi selectbox
        opsi_tahun = df2['Tahun'].unique().tolist()

        # Membuat selectbox untuk memilih tahun
        selected_tahun = st.selectbox('Pilih Tahun', opsi_tahun, index=len(opsi_tahun) - 1, key="tahun_pie")

        # Filter dataframe berdasarkan tahun yang dipilih
        df_filtered = df2[df2['Tahun'] == selected_tahun]

        # Membuat daftar bulan unik berdasarkan tahun yang dipilih
        opsi_bulan = df_filtered['Bulan'].unique().tolist()

        # Pilihan bulan di select slider
        selected_bulan = st.select_slider('Pilih Bulan', opsi_bulan, value=opsi_bulan[-1], key='bulan_pie')

        # Memfilter dataframe berdasarkan Tahun dan Bulan yang dipilih
        df_filtered_bulan = df_filtered[df_filtered['Bulan'] == selected_bulan]

        # Memfilter dataframe untuk nilai yang lengkap
        filtered_df1 = df_filtered_bulan.dropna(subset=['Anomali Suhu Udara Rata-Rata'])
        filtered_df2 = df_filtered_bulan.dropna(subset=['Selisih Suhu Udara Rata-Rata'])
        filtered_df3 = df_filtered_bulan.dropna(subset=['Suhu Udara Rata-Rata'])

        # Mendefinisikan range dan label untuk anomali dan selisih
        bins = [-float('inf'), -2, -1, 0, 1, 2, float('inf')]
        labels = ['< -2', '-2 s.d -1', '-1 s.d 0', '0 s.d 1', '1 s.d 2', '> 2']

        # Mendefinisikan range dan label untuk suhu udara rata-rata
        bins2 = [-float('inf'), 15, 20, 25, 30, 35, float('inf')]
        labels2 = ['< 15', '15 s.d 20', '20 s.d 25', '25 s.d 30', '30 s.d 35', '> 35']

        # Mengelompokkan data berdasarkan bins untuk kolom Anomali, Selisih, dan Suhu
        filtered_df1['Anomali Range'] = pd.cut(filtered_df1['Anomali Suhu Udara Rata-Rata'], bins=bins, labels=labels)
        filtered_df2['Mondif Range'] = pd.cut(filtered_df2['Selisih Suhu Udara Rata-Rata'], bins=bins, labels=labels)
        filtered_df3['Suhu Range'] = pd.cut(filtered_df3['Suhu Udara Rata-Rata'], bins=bins2, labels=labels2)

        # Menghitung jumlah setiap kategori untuk pie chart Anomali
        pie_data_anomali = filtered_df1['Anomali Range'].value_counts().reset_index()
        pie_data_anomali.columns = ['Anomali', 'Jumlah Stasiun']
        pie_data_anomali = pie_data_anomali.query("`Jumlah Stasiun` > 0")  # Filter out zero values

        # Menghitung jumlah setiap kategori untuk pie chart Mondif
        pie_data_mondif = filtered_df2['Mondif Range'].value_counts().reset_index()
        pie_data_mondif.columns = ['Selisih', 'Jumlah Stasiun']
        pie_data_mondif = pie_data_mondif.query("`Jumlah Stasiun` > 0")  # Filter out zero values

        # Menghitung jumlah setiap kategori untuk pie chart Suhu
        pie_data_suhu = filtered_df3['Suhu Range'].value_counts().reset_index()
        pie_data_suhu.columns = ['Suhu Udara', 'Jumlah Stasiun']
        pie_data_suhu = pie_data_suhu.query("`Jumlah Stasiun` > 0")  # Filter out zero values

        # Menghitung total jumlah stasiun
        total_stasiun_anomali = pie_data_anomali['Jumlah Stasiun'].sum()
        total_stasiun_mondif = pie_data_mondif['Jumlah Stasiun'].sum()
        total_stasiun_suhu = pie_data_suhu['Jumlah Stasiun'].sum()

        # membuat 3 kolom untuk pie chart
        col = st.columns([1,1,1], gap='small')
        with col [0]:
            # Membuat pie chart untuk Anomali
            fig_anomali = px.pie(pie_data_anomali, names='Anomali', values='Jumlah Stasiun', title=f'Anomali bulan {selected_bulan} {selected_tahun}<br>dibanding Normal 1991-2020',
                                hole=0.4, width=450, height=450, color_discrete_sequence=px.colors.sequential.Greens_r)
            
            # Update layout judul, legend
            fig_anomali.update_layout(
                title={
                    'text': f'Anomali bulan {selected_bulan} {selected_tahun}<br>dibanding Normal 1991-2020',
                    'x': 0.5,  
                    'y': 0.95,  # Posisi judul
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Derajat Celcius (°C)',
                    font=dict(size=13, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            
            # Menambahkan anotasi di tengah hole
            fig_anomali.add_annotation(dict(
                text=f'Total stasiun<br>{total_stasiun_anomali}',
                x=0.5, # menyesuaikan posisi text
                y=0.5,
                font_size=15,
                showarrow=False
            ))
            
            # Menampilkan pie chart Anomali
            st.plotly_chart(fig_anomali)

        with col[1]:
            # Membuat pie chart untuk Mondif
            fig_mondif = px.pie(pie_data_mondif, names='Selisih', values='Jumlah Stasiun', title=f'Selisih bulan {selected_bulan} {selected_tahun}<br>dibanding bulan sebelumnya',
                                hole=0.4, width=450, height=450, color_discrete_sequence=px.colors.sequential.Greens_r)
            
            # Update layout judul, legend
            fig_mondif.update_layout(
                title={
                    'text': f'Selisih bulan {selected_bulan} {selected_tahun}<br>dibanding bulan sebelumnya',
                    'x': 0.5,  
                    'y': 0.95,  # Posisi legend
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Derajat Celcius (°C)',
                    font=dict(size=13, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            
            # Menambahkan anotasi di tengah hole
            fig_mondif.add_annotation(dict(
                text=f'Total stasiun<br>{total_stasiun_mondif}',
                x=0.5, # menyesuaikan posisi text
                y=0.5,
                font_size=15,
                showarrow=False
            ))
            
            # Menampilkan pie chart Mondif
            st.plotly_chart(fig_mondif)

        with col[2]:
            # Membuat pie chart untuk Suhu
            fig_suhu = px.pie(pie_data_suhu, names='Suhu Udara', values='Jumlah Stasiun', title=f'Suhu udara rata - rata<br>bulan {selected_bulan} {selected_tahun}',
                                hole=0.4, width=450, height=450, color_discrete_sequence=px.colors.sequential.Greens_r)

            # Update layout judul, legend
            fig_suhu.update_layout(
                title={
                    'text': f'Suhu udara rata - rata<br>bulan {selected_bulan} {selected_tahun}',
                    'x': 0.5,  
                    'y': 0.95,  # Posisi judul
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Derajat Celcius (°C)',
                    font=dict(size=13, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            
            # Menambahkan anotasi di tengah hole
            fig_suhu.add_annotation(dict(
                text=f'Total stasiun<br>{total_stasiun_suhu}',
                x=0.5, # menyesuaikan posisi text
                y=0.5,
                font_size=15,
                showarrow=False
            ))

            # Menampilkan pie chart Suhu
            st.plotly_chart(fig_suhu)
    
    # mendefinisikan menu pada halaman 2
    def display_anombul():
        st.subheader("Anomali Suhu Udara Bulanan")

        # membaca file excel untuk beberapa sheet
        df = get_excel_data(file_path, sheet_name='Realtime', session_key="realtime2")
        df2 = get_excel_data(file_path, sheet_name='Series', session_key="series")

        # Data "Normal" selalu lengkap (hanya gunakan data dari tahun 2024)
        df_normal = df[df["Tahun"] == 2024][["Bulan", "Normal"]]

        # Pilihan tahun unik dari dataset
        tahun_options = sorted(df["Tahun"].unique())

        # Widget pemilihan tahun
        selected_tahun = st.selectbox("Pilih Tahun", tahun_options, index=len(tahun_options) - 1)

        # Filter data suhu berdasarkan tahun yang dipilih
        df_suhu = df[df["Tahun"] == selected_tahun][["Bulan", "Suhu"]]

        # Gabungkan dataset suhu yang dipilih dengan dataset normal (agar normal tetap penuh)
        df_final = df_normal.merge(df_suhu, on="Bulan", how="left")

        # Buat plot
        fig = px.line(df_final, x="Bulan", y=["Suhu", "Normal"],
                    labels={"value": "Derajat Celcius (°C)", "Bulan": "Bulan", "variable": ""},
                    color_discrete_map={"Suhu": "red", "Normal": "black"},
                    markers=True, width=2000, height=500)

        # Konfigurasi tampilan tooltip
        fig.update_traces(
            selector=dict(name="Suhu"),
            mode="lines+markers+text",
            text=df_final["Suhu"].map("{:.1f}".format),
            textposition="top center",
            name="Suhu Udara",
            hovertemplate="<b>Bulan</b>: %{x}<br><b>Suhu Udara</b>: %{y:.1f}°C<extra></extra>"
        )

        fig.update_traces(
            selector=dict(name="Normal"),
            mode="lines+markers+text",
            text=df_final["Normal"].map("{:.1f}".format),
            textposition="top center",
            name="Normal 1991-2020",
            hovertemplate="<b>Bulan</b>: %{x}<br><b>Normal</b>: %{y:.1f}°C<extra></extra>"
        )

        # update layout chart terkait judul dan legend
        fig.update_layout(title={'text':f"Grafik Suhu Udara Rata-Rata Bulanan Indonesia Tahun {selected_tahun}",'x': 0.5, 'y': 0.95,
                            'xanchor': 'center', 'yanchor': 'top','font': {'size': 22}},
                            legend=dict(
                            orientation='h',  # Horizontal
                            yanchor='top',  # top, bottom
                            y=-0.2,  # posisi sumbu y
                            xanchor='center',  # center, left
                            x=0.5  # posisi sumbu x
                        ),
                        xaxis=dict(
                            tickfont=dict(size=14),  # Mengatur ukuran angka y-axis
                            titlefont=dict(size=16),  # Mengatur ukuran teks judul y-axis
                        ),
                        yaxis=dict(
                            tickfont=dict(size=14),  # Mengatur ukuran angka y-axis
                            titlefont=dict(size=16),  # Mengatur ukuran teks judul y-axis
                        ))

        st.plotly_chart(fig)

        # Membuat selectbox untuk memilih bulan
        bulan_options = df2.columns[2:]  # Mendapatkan nama-nama bulan dari kolom ke-3 hingga akhir
        # Membuat daftar tahun unik untuk opsi radio
        selected_bulan = st.selectbox('Pilih Bulan', bulan_options)

        # Filter data untuk bulan yang dipilih
        filtered_data = df2[['Tahun', 'Param', selected_bulan]]

        # Memisahkan data untuk Suhu dan Anomali
        suhu_data = filtered_data[filtered_data['Param'] == 'Suhu']
        anomali_data = filtered_data[filtered_data['Param'] == 'Anomali']
        
        # Membuat grafik dengan dua y-axes
        fig_multi = go.Figure()

        # Menambahkan garis untuk Suhu
        fig_multi.add_trace(go.Scatter(
                x=suhu_data['Tahun'],
                y=suhu_data[selected_bulan],
                mode='lines+markers+text',
                name='Suhu Udara Bulanan',
                text=suhu_data[selected_bulan].map('{:.1f}'.format),
                textposition='bottom center',
                line=dict(color='blue'),
                yaxis='y1',
                hovertemplate=
                '<b>Tahun</b>: %{x}<br>' +
                '<b>Suhu Udara Rata-Rata</b>: %{y:.2f} °C<extra></extra>'
            ))

        # Menambahkan garis untuk Anomali
        fig_multi.add_trace(go.Scatter(
                x=anomali_data['Tahun'],
                y=anomali_data[selected_bulan],
                mode='lines+markers+text',
                name='Anomali',
                text=anomali_data[selected_bulan].map('{:.1f}'.format),
                textposition='top center',
                line=dict(color='red'),
                yaxis='y2',
                hovertemplate=
                '<b>Tahun</b>: %{x}<br>' +
                '<b>Anomali</b>: %{y:.2f} °C<extra></extra>'
            ))

        # Menyesuaikan layout
        fig_multi.update_layout(
                title={'text': f"Grafik Anomali dan Suhu Udara Rata-Rata Bulan {selected_bulan} 1981-2025",
                       'x': 0.5, 'y': 0.9, 'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 22}},
                width=2000,
                height=500,
                xaxis=dict(
                    tickfont=dict(size=14),  # Mengatur ukuran angka y-axis
                    titlefont=dict(size=16),  # Mengatur ukuran teks judul y-axis
                    title='Tahun'),
                yaxis=dict(
                    tickfont=dict(size=14),  # Mengatur ukuran angka y-axis
                    titlefont=dict(size=16, color='black'),  # Mengatur ukuran teks judul y-axis
                    title='Suhu (°C)',  # Label y-axis untuk Suhu
                    color='black',  # Warna garis untuk Suhu
                    side='left',  # Menempatkan y-axis untuk Suhu di sebelah kiri
                    range=[25,30],
                    dtick=1,
                    showgrid=False  # Warna judul y-axis untuk Suhu
                ),
                yaxis2=dict(
                    tickfont=dict(size=14),  # Mengatur ukuran angka y-axis
                    titlefont=dict(size=16, color='black'),  # Mengatur ukuran teks judul y-axis
                    title='Anomali (°C)',  # Label y-axis untuk Anomali
                    color='black',  # Warna garis untuk Anomali
                    overlaying='y',  # Menumpuk y-axis untuk Anomali di atas y-axis untuk Suhu
                    side='right',  # Menempatkan y-axis untuk Anomali di sebelah kanan
                    range=[-1,1.5],
                        #dtick=0.2  # Warna judul y-axis untuk Anomali
                ),
                legend=dict(
                    orientation='h',  
                    yanchor='bottom',  
                    y=-0.4,  
                    xanchor='center', 
                    x=0.5  
                )
            )

        # Menampilkan line chart dengan 2 y-axis
        st.plotly_chart(fig_multi)

        # # Menampilkan grafik gabungan suhu dan anomali
        # st.plotly_chart(fig_series)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''Umumnya suhu udara rata-rata bulanan di tahun 2024 lebih tinggi daripada nilai normalnya.
                        Bila dibandingan dengan tahun-tahun sebelumnya, tahun 2024 menjadi salah satu tahun dengan
                        nilai suhu udara rata-rata tertinggi. Normal suhu udara secara klimatologis yang digunakan
                        di Indonesia menggunakan periode 1991-2020.'''))

        st.divider()

        # peta anomali, mondif, suhu bulanan
        df4 = get_excel_data(file_path, sheet_name='GIS', session_key="gis2")

        # Menambahkan filter tahun
        tahun_options = df4['Tahun'].unique()
        selected_tahun = st.selectbox("Pilih Tahun", sorted(tahun_options, reverse=True))

        # Menyaring dataframe berdasarkan tahun terpilih
        df_filtered_tahun = df4[df4['Tahun'] == selected_tahun]

        # Menambahkan filter bulan berdasarkan tahun yang dipilih
        bulan_options = df_filtered_tahun['Bulan'].unique()
        selected_bulan = st.select_slider("Pilih Bulan", bulan_options, value=bulan_options[-1], key='peta')

        # Menyaring dataframe berdasarkan bulan yang dipilih
        filtered_df2 = df_filtered_tahun[df_filtered_tahun['Bulan'] == selected_bulan]

        # Kolom parameter dijadikan list pilihan
        param = df4.columns[5:].tolist()

        # visualisasi berdasarkan pilihan parameter
        selected_param = st.selectbox("Pilih Kondisi Suhu Udara", param)

        # daftar tema / warna
        colorscale = st.selectbox("Pilih Tema Warna", ('Biru-Merah', 'Merah', 'Biru',
                'Biru-Kuning-Merah', 'Pelangi'))
        
        if colorscale == 'Biru':
                selected_colorscale = 'blues'
        elif colorscale == 'Merah':
                selected_colorscale = 'reds'
        elif colorscale == 'Biru-Merah':
                selected_colorscale = 'rdbu_r'
        elif colorscale == 'Biru-Kuning-Merah':
                selected_colorscale = 'rdylbu_r'
        elif colorscale == 'Pelangi':
                selected_colorscale = 'rainbow'

        # kolom tambahan
        col1,col2 = st.columns([0.5,0.5])

        with col1:
            Bar1 = st.number_input('Rentang Awal Legend', min_value=float(-100), max_value=float(100), value=float(filtered_df2[selected_param].min()), step=0.5)
        with col2:
            Bar2 = st.number_input('Rentang Awal Legend', min_value=float(-100), max_value=float(100), value=float(filtered_df2[selected_param].max()), step=0.5)

        # membuat gambar / peta
        fig = go.Figure()

        # menambahkan colorbar dan menyesuaikan marker
        fig.add_trace(go.Scattermapbox(
                lat=filtered_df2['Lat'],
                lon=filtered_df2['Lon'],
                mode='markers',
                marker=go.scattermapbox.Marker(
                    size=20,
                    color=filtered_df2[selected_param],
                    colorscale=selected_colorscale,
                    cmin=Bar1,
                    cmax=Bar2,
                    colorbar=dict(
                        title=selected_param,
                        titlefont=dict(size=16),
                        tickfont=dict(size=14),
                        orientation='h',
                        x=0.5,
                        y=-0.15,
                        len=0.8,
                        thickness=15
                    ),
                    opacity=1
                ),
                text=filtered_df2[selected_param].apply(lambda x: f'{x:.1f}'),
                textposition="middle center",
                #textfont=dict(color='black', size=8),
                hoverinfo='text',
                hovertext=filtered_df2['Stasiun'] + '<br>' + selected_param + ': ' + filtered_df2[selected_param].apply(lambda x: f'{x:.1f}') + ' °C'
            ))

        # titik tengah koordinat
        center_lat = -2  # atur lintang
        center_lon = 118  # atur bujur

        # Update layout
        fig.update_layout(title=f"Peta Sebaran {selected_param} Bulan {selected_bulan} {selected_tahun}",
                            title_font=dict(size=24),  # ukuran font
                            title_x=0.15,  # posisi judul dari sumbu x
                            title_y=0.98,
                            mapbox_style="open-street-map",
                            mapbox_zoom=3.8,
                            mapbox_center={"lat": center_lat, "lon": center_lon},
                            margin={"b": 0, "t":50},
                            height=600,
                            width=2000,
                            showlegend=False)

        # Display peta
        st.plotly_chart(fig)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''
                        **Anomali Suhu Udara Rata-Rata :**
                        *Selisih Suhu Udara Rata-Rata Bulan Terpilih dengan Normal 1991-2020.*'''))
            st.caption(('''
                        **Selisih Suhu Udara Rata-Rata :**
                        *Selisih Suhu Udara Rata-Rata Bulan Terpilih dengan Bulan Sebelumnya.*'''))
                
    # definisikan menu ke 2 pada halaman 2
    def display_anomtah():
        # membaca data excel
        df6 = get_excel_data(file_path, sheet_name='Stripes', session_key="stripes")

        # menyusun data sesuai tahun
        data = df6.sort_values(by='Tahun')

        # judul
        st.subheader("Anomali Suhu Udara Tahunan")

        # menjadikan kolom sebagai data list
        options = data.columns[1:].tolist()

        # kolom yang dipilih untuk visualisasi
        selected_column = st.selectbox("Pilih Wilayah", options)

        # # Menentukan zmin dan zmax dari seluruh data untuk konsistensi colorbar
        # global_min = data[options].min().min()  # nilai minimum dari semua kolom
        # global_max = data[options].max().max()  # nilai maksimum dari semua kolom

        # Menentukan zmin dan zmax untuk konsistensi colorbar
        global_min = -0.75  # Tetapkan nilai minimum
        global_max = 0.75   # Tetapkan nilai maksimum
 
        # Your custom color map
        mycmap = ['#08306b', '#08519c', '#2171b5', '#4292c6', '#6baed6', '#9ecae1', 
                '#c6dbef', '#deebf7', '#fee0d2', '#fcbba1', '#fc9272', '#fb6a4a', 
                '#ef3b2c', '#cb181d', '#a50f15', '#67000d']

        # Convert the list of hex colors to Plotly color scale format
        def hex_to_plotly_cmap(hex_colors, num_colors=100):
            cmap = LinearSegmentedColormap.from_list("custom", hex_colors, N=num_colors)
            colors_list = [cmap(i / (num_colors - 1)) for i in range(num_colors)]
            plotly_colorscale = [[i / (num_colors - 1), to_hex(colors_list[i])] for i in range(num_colors)]
            return plotly_colorscale

        # Generate Plotly colorscale from your custom colors
        plotly_cmap = hex_to_plotly_cmap(mycmap, num_colors=100)

        # Membuat warming stripes sesuai pilihan kolom
        def create_temperature_stripe(data, column, zmin, zmax):
            fig = px.imshow(
                [data[column]],
                labels={'x': 'Tahun', 'color': 'Anomali (°C)'},
                x=data['Tahun'].astype(str),
                color_continuous_scale=plotly_cmap, #rdbu_r untuk default warna biru ke merah
                aspect="auto",
                zmin=zmin,  # set zmin
                zmax=zmax   # set zmax
            )
            fig.update_yaxes(showticklabels=False)  # menyembunyikan y-axis
            # update layout chart
            fig.update_layout(
                coloraxis_colorbar=dict(tickformat='.2f', title="°C", tickfont=dict(size=14), titlefont=dict(size=16)),
                xaxis={'side': 'bottom'},
                title={'text': f"Warming Stripes di {column}", 'x':0.45, 'y':0.95,
                    'xanchor':'center', 'yanchor':'top',
                    'font':{'size':22,'family':'Arial, sans-serif'}},
                width=2000,  # ukuran gambar
                height=600,
            )
            fig.update_xaxes(
                tickangle=360,
                tickfont=dict(size=14),
                titlefont=dict(size=16))  # posisi sumbu-x pada chart (kemiringan)
            fig.update_traces(hovertemplate='Tahun: %{x}<br>Anomali: %{z:.2f}°C<extra></extra>')
            return fig

        # Plot warming stripes sesuai kolom
        fig = create_temperature_stripe(data, selected_column, global_min, global_max)

        # Display warming stripes
        st.plotly_chart(fig)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''**Warming Stripes** adalah visualisasi data yang diciptakan oleh Professor Ed Hawkins
                        dari University of Reading, Inggris. Visualisasi ini menggambarkan perubahan suhu udara pada suatu lokasi
                        selama periode tertentu dalam bentuk garis-garis berwarna. Setiap garis mewakili satu tahun,
                        dengan warna biru menunjukkan tahun-tahun yang lebih dingin dari rata-rata, sedangkan warna merah
                        menunjukkan tahun-tahun yang lebih hangat. Semakin gelap warna biru atau merah,
                        semakin besar nilai penyimpangan (anomali) suhu udara dari rata-rata.'''))

        st.divider()

        # Membaca data excel
        df7 = get_excel_data(file_path, sheet_name='Periode', session_key="periode")

        # Judul
        st.subheader('Perbandingan Anomali Suhu Udara Antar Stasiun')

        # Menjadikan stasiun sebagai komponen unik
        unique_stations = df7['Stasiun'].unique()

        # Memilih stasiun (max 5 pilihan)
        selected_stations = st.multiselect("Pilih Lokasi (max 5)", unique_stations, default=unique_stations[:5])

        # Display peringatan ketika pilihan > 5 stasiun
        if len(selected_stations) > 5:
            st.warning("Anda hanya dapat memilih maksimal 5 stasiun. Silakan kurangi pilihan Anda.")
            selected_stations = selected_stations[:5]

        # Filter data berdasarkan pilihan stasiun
        filtered_data = df7[df7['Stasiun'].isin(selected_stations)]

        # Menjadikan kolom periode dari filter data sebagai komponen unik
        unique_periods = filtered_data.columns[5:].tolist()

        # Memilih periode
        selected_period = st.selectbox("Pilih Periode", unique_periods, key='multi')

        # Membuat dataframe yang hanya berisi Bulan, Stasiun, dan periode terpilih
        period_data = filtered_data[['Bulan', 'Stasiun', selected_period]].copy()

        # Mengganti nama kolom periode terpilih agar lebih konsisten
        period_data = period_data.rename(columns={selected_period: 'Temperature Anomaly'})

        # Menghitung y_min dan y_max dari kolom 'Temperature Anomaly' untuk semua stasiun terpilih
        overall_y_min = filtered_data[selected_period].min()  # Nilai minimum dari semua stasiun terpilih
        overall_y_max = filtered_data[selected_period].max()  # Nilai maksimum dari semua stasiun terpilih

        # Tambahkan sedikit margin agar grafik tidak terlalu mepet di sumbu y
        y_margin = (overall_y_max - overall_y_min) * 0.1 if overall_y_max != overall_y_min else 0.1
        y_min = overall_y_min - y_margin
        y_max = overall_y_max + y_margin

        # Membuat line chart dengan data dan range y-axis yang disesuaikan
        fig = px.line(period_data, x='Bulan', y='Temperature Anomaly', color='Stasiun', line_shape='linear',
                    labels={'Temperature Anomaly': 'Anomali (°C)', 'Bulan': 'Bulan', 'Stasiun': ''},
                    template='plotly_dark')

        # Update layout dengan range y-axis yang disesuaikan
        fig.update_layout(
            title={'text': f"Anomali Suhu Udara Bulanan Antar Stasiun Pada Periode {selected_period}",
                'x': 0.5, 'y': 0.95, 'xanchor': 'center', 'yanchor': 'top',
                'font': {'size': 22}},
            width=2000,
            height=500,
            margin={'t': 80},
            legend=dict(
                orientation='h',
                yanchor='bottom',
                y=-0.4,
                xanchor='center',
                x=0.5,
            ),
            xaxis=dict(
                tickfont=dict(size=14),
                titlefont=dict(size=16)
            ),
            yaxis=dict(
                tickfont=dict(size=14),
                titlefont=dict(size=16),
                range=[y_min, y_max]  # Rentang y-axis mencakup semua data stasiun dan periode terpilih
            )
        )

        # Menambahkan titik label pada line chart
        fig.update_traces(
            mode='lines+markers',
            text=period_data['Temperature Anomaly'].map('{:.2f}'.format),
            textposition='top center'
        )

        # Display line chart
        st.plotly_chart(fig)

    # definisikan menu ke 3 pada halaman 2
    def display_tren():
        # Fungsi untuk memuat konten HTML

        # judul
        st.header("Analisis Laju Perubahan di Indonesia")

        path_slope_ch = "data/SLOPE_CH_2025_new.xlsx"

        # Pilihan tab lazy (hanya render yang aktif)
        active_tren = st.radio("Pilih Parameter Analisis:", ["Laju Perubahan Curah Hujan", "Laju Perubahan Suhu Udara"], horizontal=True, key="tren_param_radio")
        if active_tren == "Laju Perubahan Curah Hujan":
            # Membaca data dan memilih kolom tertentu
            df_CH = get_excel_data1(path_slope_ch, session_key="slope_ch")  # Sesuaikan dengan nama file CSV Anda
            selected_parameter = st.selectbox(
                "Pilih Parameter untuk Ditampilkan:",
                ["PRECTOT", "R50", "HH", "HH>20mm", "HH>50mm", "HH>100mm", "FH20", "FH50", "FH100", 
                "CDD", "CWD", "SDII", "RX1DAY", "RX5DAY", "RX7DAY", "RX10DAY", "R95P", "R99P", 
                "R95pTOT", "R99pTOT"]
            )

            with st.expander(":blue-background[Deskripsi Parameter :]"):
                st.caption(('''**PRECTOT** : Total curah hujan dalam periode waktu tertentu,
                            **R50** : Jumlah hari dalam periode waktu di mana curah hujan melebihi 50 mm,
                            **HH** : Jumlah hari dengan curah hujan lebih dari 0 mm.,
                            **HH>20mm** : Jumlah hari dengan curah hujan lebih dari 20 mm,
                            **HH>50mm** : Jumlah hari dengan curah hujan lebih dari 50 mm,
                            **HH>100mm** : Jumlah hari dengan curah hujan lebih dari 100 mm,
                            **FH20** : Fraksi hari dengan curah hujan lebih dari 20 mm dari total hari dalam periode waktu,
                            **FH50** : Fraksi hari dengan curah hujan lebih dari 50 mm dari total hari dalam periode waktu,
                            **FH100** : Fraksi hari dengan curah hujan lebih dari 100 mm dari total hari dalam periode waktu,
                            **CDD** : Jumlah hari kering (tanpa hujan) berturut-turut,
                            **CWD** : Jumlah hari basah (kejadian hujan) berturut-turut,
                            **SDII** : Rata-rata curah hujan per hari pada hari-hari dengan curah hujan,
                            **RX1DAY** : Curah hujan maksimum dalam 1 hari selama periode waktu tertentu,
                            **RX5DAY** : Curah hujan maksimum dalam 5 hari selama periode waktu tertentu,
                            **RX7DAY** : Curah hujan maksimum dalam 7 hari selama periode waktu tertentu,
                            **RX10DAY** : Curah hujan maksimum dalam 10 hari selama periode waktu tertentu,
                            **R95P** : Curah hujan yang berada di persentil ke-95, menunjukkan intensitas curah hujan ekstrem,
                            **R99P** : Curah hujan yang berada di persentil ke-99, menunjukkan intensitas curah hujan sangat ekstrem,
                            **R95pTOT** : Total curah hujan dari hari-hari dengan curah hujan di atas persentil ke-95,
                            **R99pTOT** : Total curah hujan dari hari-hari dengan curah hujan di atas persentil ke-99.'''))

            # Filter kolom yang dipilih
            lat_valid = df_CH['Lat']
            lon_valid = df_CH['Lon']
            var_valid = df_CH[selected_parameter]

            if selected_parameter == "PRECTOT" : 
                name = "Total curah hujan tahunan"
            elif selected_parameter == "R50" : 
                name = "Jumlah hari dalam setahun di mana curah hujan melebihi 50 mm"
            elif selected_parameter == "HH" :
                name = "Jumlah hari dalam setahun dengan curah hujan lebih dari 0 mm"
            elif selected_parameter == "HH>20mm" :
                name = "Jumlah hari dalam setahun dengan curah hujan lebih dari 20 mm"
            elif selected_parameter == "HH>50mm" :
                name = "Jumlah hari dalam setahun dengan curah hujan lebih dari 50 mm"
            elif selected_parameter == "HH>100mm" :
                name = "Jumlah hari dalam setahun dengan curah hujan lebih dari 100 mm"
            elif selected_parameter == "H20" :
                name = "Fraksi hari dengan curah hujan lebih dari 20 mm dari total hari dalam setahun"
            elif selected_parameter == "FH50" :
                name = "Fraksi hari dengan curah hujan lebih dari 50 mm dari total hari dalam setahun"
            elif selected_parameter == "FH100" :
                name = "Fraksi hari dengan curah hujan lebih dari 100 mm dari total hari dalam setahun"
            elif selected_parameter == "CDD" :
                name = "Jumlah hari kering (tanpa hujan) berturut-turut"
            elif selected_parameter == "CWD" :
                name = "Jumlah hari basah (kejadian hujan) berturut-turut"
            elif selected_parameter == "SDII" :
                name = "Rata-rata curah hujan per hari pada hari-hari hujan"
            elif selected_parameter == "RX1DAY" :
                name = "Curah hujan maksimum dalam 1 hari selama setahun"
            elif selected_parameter == "RX5DAY" :
                name = "Curah hujan maksimum dalam 5 hari selama setahun"
            elif selected_parameter == "RX7DAY" :
                name = "Curah hujan maksimum dalam 7 hari selama setahun"
            elif selected_parameter == "RX10DAY" :
                name = "Curah hujan maksimum dalam 10 hari selama setahun"
            elif selected_parameter == "R95P" :
                name = "Curah hujan yang berada di persentil ke-95"
            elif selected_parameter == "R99P" :
                name = "Curah hujan yang berada di persentil ke-99"
            elif selected_parameter == "R95pTOT" :
                name = "Total curah hujan pada hari dengan curah hujan di atas persentil ke-95"
            elif selected_parameter == "R99pTOT" :
                name = "Total curah hujan pada hari dengan curah hujan di atas persentil ke-99"

            if selected_parameter == ["R50", "HH", "HH>20mm", "HH>50mm", "HH>100mm", "FH20", "FH50", "FH100", 
                "CDD", "CWD",]:
                    judul = "Laju perubahan (hari/tahun)"
            else:
                judul = "Laju perubahan (mm/tahun)"

            # kolom tambahan
            col1,col2,col3 = st.columns([0.2,0.4,0.4])

            with col1:
                # Add a checkbox to toggle colorbar reversal
                st.write("")
                st.write("")
                reverse_colorbar = st.toggle("Balik Warna Legend", value=False, key='ch')
            with col2:
                Bar1 = st.number_input('Rentang Awal Legend', min_value=float(-250), max_value=float(250), value=float(df_CH[selected_parameter].min()), step=0.1)
            with col3:
                Bar2 = st.number_input('Rentang Awal Legend', min_value=float(-250), max_value=float(250), value=float(df_CH[selected_parameter].max()), step=0.1)

            # Define colorscale and reverse it if toggle is checked
            colorscale = 'RdBu'
            if reverse_colorbar:
                colorscale = colorscale + '_r'

            # Menggunakan Scattermapbox untuk peta dengan marker
            fig_CH = go.Figure()

            fig_CH.add_trace(go.Scattermapbox(
                lat=lat_valid,
                lon=lon_valid,
                mode='markers',
                marker=go.scattermapbox.Marker(
                    size=20,  # Ukuran marker
                    color=var_valid,
                    colorscale=colorscale,
                    cmin=Bar1,  # Nilai minimum untuk colorscale
                    cmax=Bar2,  # Nilai maksimum untuk colorscale
                    colorbar=dict(
                        title=judul,
                        titlefont=dict(size=16),
                        tickfont=dict(size=14),
                        orientation='h',  # Horizontal
                        x=0.5,  # Posisi horizontal colorbar
                        y=-0.15,  # Posisi vertical colorbar
                        len=0.7,  # Panjang colorbar
                        thickness=15,  # Ketebalan colorbar
                    ),
                    opacity=1
                ),
                text=[f'Lat: {lat:.2f}<br>Lon: {lon:.2f}<br>{selected_parameter}: {val:.2f}' 
                    for val, lat, lon in zip(var_valid, lat_valid, lon_valid)],
                hoverinfo='text',
                showlegend=False
            ))

            # # Titik tengah koordinat peta
            # center_lat = df['Lat'].mean()
            # center_lon = df['Lon'].mean()
            # titik tengah koordinat
            center_lat = -2
            center_lon = 118

            # Update layout peta
            fig_CH.update_layout(
                mapbox=dict(
                    style="open-street-map",  # Gaya peta
                    center={"lat": center_lat, "lon": center_lon},  # Titik tengah peta
                    zoom=3.8,  # Level zoom peta
                ),
                width=2000,  # Lebar peta
                height=600,  # Tinggi peta
                title={'text': f'Peta Laju Perubahan {name}<br>Tahun {_yr_min_ch}-{_yr_max_ch}', 'x': 0.5, 'y': 0.95,
                    'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 22}},
                autosize=True,
                margin={"r": 0, "t": 80, "l": 0, "b": 0}
            )

            # Tampilkan peta di Streamlit
            st.divider()
            st.plotly_chart(fig_CH)

            # Baca data dari file CSV
            file_trench = "data/INDEK_CH_2025_new.xlsx"
            
            df_trench = get_excel_data1(file_trench, session_key="trench")

            # Deteksi tahun awal dan akhir secara dinamis dari data
            _yr_col_ch = "Year" if "Year" in df_trench.columns else (df_trench.columns[df_trench.columns.str.upper() == "YEAR"][0] if any(df_trench.columns.str.upper() == "YEAR") else None)
            if _yr_col_ch and not df_trench.empty:
                _yr_min_ch = int(df_trench[_yr_col_ch].min())
                _yr_max_ch = int(df_trench[_yr_col_ch].max())
            else:
                _yr_min_ch, _yr_max_ch = 1981, 2025

            # Pilih station dan parameter
            station_list = df_trench['StatName'].unique()
            parameter_list = df_trench.columns[1:-1]  # Mengambil semua parameter kecuali 'Year' dan 'Station'

            # Membuat selectbox untuk memilih station dan parameter
            selected_station = st.selectbox('Pilih Station:', station_list, key='ch1')
            selected_parameter = st.selectbox('Pilih Parameter:', parameter_list, key='ch2')

            # Filter data berdasarkan station yang dipilih
            filtered_df_trench = df_trench[df_trench['StatName'] == selected_station].copy()

            # Menghapus baris dengan nilai kosong pada kolom 'Year' dan parameter yang dipilih
            filtered_df_trench = filtered_df_trench.dropna(subset=['Year', selected_parameter])

            # Hitung slope (kemiringan) menggunakan regresi linear
            x = filtered_df_trench['Year']
            y = filtered_df_trench[selected_parameter]
            slope, intercept = np.polyfit(x, y, 1)  # 1 untuk regresi linear

            # Tambahkan garis trend ke grafik menggunakan persamaan regresi linear
            filtered_df_trench['Trend'] = intercept + slope * filtered_df_trench['Year']

            # Membuat grafik time series dengan Plotly
            fig_trench = px.line(
                filtered_df_trench,
                x='Year',
                y=selected_parameter,
                title=f'Grafik Laju Perubahan {name} Periode {_yr_min_ch}-{_yr_max_ch}<br>di {selected_station}',
                labels={'Year': 'Tahun', selected_parameter: 'Nilai Indeks'}
            )

            # Tambahkan garis trend ke grafik
            fig_trench.add_scatter(
                x=filtered_df_trench['Year'],
                y=filtered_df_trench['Trend'],
                mode='lines',
                name='Laju Perubahan',
                line=dict(dash='dash', color='red')  # Garis putus-putus berwarna merah
            )

            # Memperbarui layout untuk mengatur posisi legend di bawah
            fig_trench.update_layout(
                title={'x': 0.5, 'y': 0.95, 'xanchor': 'center', 'yanchor': 'top',
                            'font': {'size': 21}},
                legend=dict(
                    orientation="h",  # Mengatur orientasi legend menjadi horizontal
                    yanchor="bottom",  # Mengatur titik jangkar vertikal
                    y=-0.2,  # Mengatur posisi vertikal legend (di bawah plot area)
                    xanchor="center",  # Mengatur titik jangkar horizontal
                    x=0.06  # Mengatur posisi horizontal legend (tengah plot area)
                ),
                xaxis=dict(tickfont=dict(size=14),titlefont=dict(size=16)),
                yaxis=dict(tickfont=dict(size=14),titlefont=dict(size=16)),
                width=2000,
                height=500,
            )

            # Menambahkan anotasi nilai slope di dalam grafik
            fig_trench.add_annotation(
                x=x.max(),  # Posisi rata-rata tahun di sumbu x
                y=y.max(),  # Posisi maksimum nilai parameter di sumbu y
                text=f"Laju Perubahan : {slope:.3f}",  # Teks anotasi
                showarrow=False,  # Tidak perlu tanda panah
                font=dict(size=12, color='red'),  # Ukuran dan warna font
                bgcolor='white',  # Latar belakang anotasi
                bordercolor='red',  # Warna border anotasi
                borderwidth=1  # Lebar border anotasi
            )

            # Tampilkan grafik di Streamlit
            st.plotly_chart(fig_trench)

        elif active_tren == "Laju Perubahan Suhu Udara":
            # Membaca data dan memilih kolom tertentu
            path_temp = "data/SLOPE_TEMP_2025_new.xlsx"
            df_TEMP = get_excel_data1(path_temp, session_key="slope_temp")  # Sesuaikan dengan nama file CSV Anda
            selected_parameter = st.selectbox(
                "Pilih Parameter untuk Ditampilkan:",
                ["TMm","TMx","TMn","TXm","TXx","TXn","TNx","TNn","TNm","DTR","ETR"]
            )
            with st.expander(":blue-background[Deskripsi Parameter :]"):
                st.caption(('''**TMm** : Nilai rata-rata harian untuk suhu udara rata-rata pada periode tertentu,
                            **TMx** : Nilai maksimum harian untuk suhu udara rata-rata pada periode tertentu,
                            **TMn** : Nilai minimum harian untuk suhu udara rata-rata pada periode tertentu,
                            **TXm** : Nilai rata-rata harian untuk suhu udara maksimum pada periode tertentu,
                            **TXx** : Nilai maksimum harian untuk suhu udara maksimum pada periode tertentu,
                            **TXn** : Nilai minimum harian untuk suhu udara maksimum pada periode tertentu,
                            **TNm** : Nilai rata-rata harian untuk suhu udara minimum pada periode tertentu,
                            **TNx** : Nilai maksimum harian untuk suhu udara minimum pada periode tertentu,
                            **TNn** : Nilai minimum harian untuk suhu udara minimum pada periode tertentu,
                            **DTR** : Perbedaan antara suhu maksimum dan suhu minimum pada periode tertentu,
                            **ETR** : Perbedaan antara suhu ekstrem maksimum dan minimum pada periode tertentu.'''))

            # Filter kolom yang dipilih
            lat_valid = df_TEMP['Lat']
            lon_valid = df_TEMP['Lon']
            var_valid = df_TEMP[selected_parameter]

            if selected_parameter == "TMm" :
                title = "Nilai rata-rata harian untuk suhu udara rata-rata dalam setahun"
            elif selected_parameter == "TMx" :
                title = "Nilai maksimum harian untuk suhu udara rata-rata dalam setahun"
            elif selected_parameter == "TMn" :
                title = "Nilai minimum harian untuk suhu udara rata-rata dalam setahun"
            elif selected_parameter == "TXm" :
                title = "Nilai rata-rata harian untuk suhu udara maksimum dalam setahun"
            elif selected_parameter == "TXx" :
                title = "Nilai maksimum harian untuk suhu udara maksimum dalam setahun"
            elif selected_parameter == "TXn" :
                title = "Nilai minimum harian untuk suhu udara maksimum dalam setahun"
            elif selected_parameter == "TNm" :
                title = "Nilai rata-rata harian untuk suhu udara minimum dalam setahun"
            elif selected_parameter == "TNx" :
                title = "Nilai maksimum harian untuk suhu udara minimum dalam setahun"
            elif selected_parameter == "TNn" :
                title = "Nilai minimum harian untuk suhu udara minimum dalam setahun"
            elif selected_parameter == "DTR" :
                title = "Perbedaan antara suhu maksimum dan suhu minimum dalam setahun"
            elif selected_parameter == "ETR" :
                title = "Perbedaan antara suhu ekstrem maksimum dan minimum dalam setahun"

            # kolom tambahan
            col1,col2,col3 = st.columns([0.2,0.4,0.4])

            with col1:
                # Add a checkbox to toggle colorbar reversal
                st.write("")
                st.write("")
                reverse_colorbar = st.toggle("Balik Warna Legend", value=False, key='temp')
            with col2:
                Bar1 = st.number_input('Rentang Awal Legend', min_value=float(-50), max_value=float(50), value=float(df_TEMP[selected_parameter].min()), step=0.1)
            with col3:
                Bar2 = st.number_input('Rentang Awal Legend', min_value=float(-50), max_value=float(50), value=float(df_TEMP[selected_parameter].max()), step=0.1)

            # Define colorscale and reverse it if toggle is checked
            colorscale = 'RdBu'
            if reverse_colorbar:
                colorscale = colorscale + '_r'

            # Menggunakan Scattermapbox untuk peta dengan marker
            fig_TEMP = go.Figure()

            fig_TEMP.add_trace(go.Scattermapbox(
                lat=lat_valid,
                lon=lon_valid,
                mode='markers',
                marker=go.scattermapbox.Marker(
                    size=20,  # Ukuran marker
                    color=var_valid,
                    colorscale=colorscale,
                    cmin=Bar1,  # Nilai minimum untuk colorscale
                    cmax=Bar2,  # Nilai maksimum untuk colorscale
                    colorbar=dict(
                        title='Laju perubahan (°C/tahun)',
                        titlefont=dict(size=16),
                        tickfont=dict(size=14),
                        orientation='h',  # Horizontal
                        x=0.5,  # Posisi horizontal colorbar
                        y=-0.15,  # Posisi vertical colorbar
                        len=0.7,  # Panjang colorbar
                        thickness=15,  # Ketebalan colorbar
                    ),
                    opacity=1
                ),
                text=[f'Lat: {lat:.2f}<br>Lon: {lon:.2f}<br>{selected_parameter}: {val:.2f}' 
                    for val, lat, lon in zip(var_valid, lat_valid, lon_valid)],
                hoverinfo='text',
                showlegend=False
            ))

            # # Titik tengah koordinat peta
            # center_lat = df['Lat'].mean()
            # center_lon = df['Lon'].mean()
            # titik tengah koordinat
            center_lat = -2
            center_lon = 118

            # Update layout peta
            fig_TEMP.update_layout(
                mapbox=dict(
                    style="open-street-map",  # Gaya peta
                    center={"lat": center_lat, "lon": center_lon},  # Titik tengah peta
                    zoom=3.8,  # Level zoom peta
                ),
                width=2000,  # Lebar peta
                height=600,  # Tinggi peta
                title={'text': f'Peta Laju Perubahan {title}<br>Tahun {_yr_min_temp}-{_yr_max_temp}', 'x': 0.5, 'y': 0.95,
                    'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 22}},
                autosize=True,
                margin={"r": 0, "t": 80, "l": 0, "b": 0}
            )

            st.divider()

            # Tampilkan peta di Streamlit
            st.plotly_chart(fig_TEMP)

            # Baca data dari file CSV
            file_trentemp = "data/INDEK_TEMP_2025_new.xlsx"
            
            df_trentemp = get_excel_data1(file_trentemp, session_key="trentemp")

            # Deteksi tahun awal dan akhir secara dinamis dari data
            _yr_col_temp = "YEAR" if "YEAR" in df_trentemp.columns else ("Year" if "Year" in df_trentemp.columns else None)
            if _yr_col_temp and not df_trentemp.empty:
                _yr_min_temp = int(df_trentemp[_yr_col_temp].min())
                _yr_max_temp = int(df_trentemp[_yr_col_temp].max())
            else:
                _yr_min_temp, _yr_max_temp = 1981, 2025

            # Pilih station dan parameter
            station_list = df_trentemp['StatName'].unique()
            parameter_list = df_trentemp.columns[1:11]  # Mengambil semua parameter kecuali 'Year' dan 'Station'

            # Membuat selectbox untuk memilih station dan parameter
            selected_station = st.selectbox('Pilih Station:', station_list, key='temp1')
            selected_parameter = st.selectbox('Pilih Parameter:', parameter_list, key='temp2')

            # Filter data berdasarkan station yang dipilih
            filtered_df_trentemp = df_trentemp[df_trentemp['StatName'] == selected_station].copy()

            # Menghapus baris dengan nilai kosong pada kolom 'Year' dan parameter yang dipilih
            filtered_df_trentemp = filtered_df_trentemp.dropna(subset=['YEAR', selected_parameter])

            # Hitung slope (kemiringan) menggunakan regresi linear
            x = filtered_df_trentemp['YEAR']
            y = filtered_df_trentemp[selected_parameter]
            slope, intercept = np.polyfit(x, y, 1)  # 1 untuk regresi linear

            # Tambahkan garis trend ke grafik menggunakan persamaan regresi linear
            filtered_df_trentemp['Trend'] = intercept + slope * filtered_df_trentemp['YEAR']

            # Membuat grafik time series dengan Plotly
            fig_trentemp = px.line(
                filtered_df_trentemp,
                x='YEAR',
                y=selected_parameter,
                title=f'Grafik Laju Perubahan {title} Periode {_yr_min_temp}-{_yr_max_temp}<br>di {selected_station}',
                labels={'YEAR': 'Tahun', selected_parameter: 'Nilai Indeks'}
            )

            # Tambahkan garis trend ke grafik
            fig_trentemp.add_scatter(
                x=filtered_df_trentemp['YEAR'],
                y=filtered_df_trentemp['Trend'],
                mode='lines',
                name='Laju Perubahan',
                line=dict(dash='dash', color='red')  # Garis putus-putus berwarna merah
            )

            # Memperbarui layout untuk mengatur posisi legend di bawah
            fig_trentemp.update_layout(
                title={'x': 0.5, 'y': 0.95, 'xanchor': 'center', 'yanchor': 'top',
                            'font': {'size': 21}},
                legend=dict(
                    orientation="h",  # Mengatur orientasi legend menjadi horizontal
                    yanchor="bottom",  # Mengatur titik jangkar vertikal
                    y=-0.2,  # Mengatur posisi vertikal legend (di bawah plot area)
                    xanchor="center",  # Mengatur titik jangkar horizontal
                    x=0.06  # Mengatur posisi horizontal legend (tengah plot area)
                ),
                xaxis=dict(tickfont=dict(size=14),titlefont=dict(size=16)),
                yaxis=dict(tickfont=dict(size=14),titlefont=dict(size=16)),
                width=2000,
                height=500,
            )

            # Menambahkan anotasi nilai slope di dalam grafik
            fig_trentemp.add_annotation(
                x=x.max(),  # Posisi rata-rata tahun di sumbu x
                y=y.max(),  # Posisi maksimum nilai parameter di sumbu y
                text=f"Laju Perubahan: {slope:.3f}",  # Teks anotasi
                showarrow=False,  # Tidak perlu tanda panah
                font=dict(size=12, color='red'),  # Ukuran dan warna font
                bgcolor='white',  # Latar belakang anotasi
                bordercolor='red',  # Warna border anotasi
                borderwidth=1  # Lebar border anotasi
            )

            # Tampilkan grafik di Streamlit
            st.plotly_chart(fig_trentemp)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''**Tren atau Laju Perubahan** adalah arah umum atau pola jangka panjang dalam data.
                        Misalnya, jika data suhu udara menunjukkan peningkatan rata-rata dari tahun ke tahun,
                        maka kita bisa mengatakan ada tren peningkatan suhu. Tren bisa bersifat positif (peningkatan),
                        negatif (penurunan), atau netral (tidak ada perubahan signifikan).'''))
            st.caption(('''Mengidentifikasi tren atau laju perubahan dalam data iklim penting untuk memahami perubahan iklim
                        dan dampaknya. Misalnya, peningkatan suhu rata-rata global adalah indikasi pemanasan global,
                        yang dapat berdampak signifikan pada lingkungan dan kehidupan manusia.'''))

    # option menu / submenu pada sidebar
    with st.sidebar:
        selected_option = option_menu("Indikator Perubahan Iklim", ["Kondisi Suhu Udara Terkini",  "Anomali Suhu Udara Bulanan", "Anomali Suhu Udara Tahunan", "Analisis Laju Perubahan"], # component custom
            icons=["stopwatch", "bar-chart-line", 'bar-chart-line-fill', 'graph-up-arrow'], 
            menu_icon="cast", default_index=0, orientation="vertical",
            styles={
                "container": {"padding": "0!important", "background-color": "#fafafa"},
                "icon": {"color": "black", "font-size": "20px"}, 
                "nav-link": {"font-size": "12px", "text-align": "left", "margin":"0px", "--hover-color": "#ededed"},
                "nav-link-selected": {"background-color": "#029118"},
                "menu-title": {"font-size": "16px", "font-weight": "bold"},
            })

    # display yg muncul apabila memilih menu sesuai definisi menu
    if selected_option == "Kondisi Suhu Udara Terkini": 
        display_terkini()
    elif selected_option == "Anomali Suhu Udara Bulanan":
        display_anombul()
    elif selected_option == "Anomali Suhu Udara Tahunan":
        display_anomtah()
    elif selected_option == "Analisis Laju Perubahan":
        display_tren()

    # tombol logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')

else:
    st.stop()