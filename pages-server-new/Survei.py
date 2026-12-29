import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import os
# import plotly.io as pio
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
    st.write(f'Halo *{name}*, Selamat Datang') # Nama akun setelah login
    logout_placeholder = st.sidebar.empty()  # posisi logout di sidebar paling bawah

    # ==========================================
    # CACHING PER-SHEET + MTIME + SESSION STATE
    # ==========================================
    file_path = "data/Anomali-Oktober-2026.xlsx"

    def _file_mtime(path):
        try:
            return os.path.getmtime(path) if os.path.exists(path) else 0
        except Exception:
            return 0

    def _resolve_survei_path(primary_path):
        candidate_paths = [
            primary_path,
            "data/Anomali-September-2026.xlsx",
            "data/Anomali-Oktober-2026.xlsx",
            "data/Anomali.xlsx",
            "data/survei nasional.xlsx",
        ]
        for p in candidate_paths:
            if os.path.exists(p):
                return p
        return primary_path

    @st.cache_data
    def load_survei_sheet(resolved_path, sheet_name, mtime=0):
        """Memuat hanya 1 sheet survei yang dibutuhkan."""
        try:
            return pd.read_excel(resolved_path, sheet_name=sheet_name)
        except Exception:
            return pd.DataFrame()

    def get_excel_data(file_path, sheet_name, session_key=None):
        resolved = _resolve_survei_path(file_path)
        mtime = _file_mtime(resolved)
        s_key = f"srv_{session_key or sheet_name}_{resolved}_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = load_survei_sheet(resolved, sheet_name, mtime=mtime)
        return st.session_state[s_key]

    @st.cache_data
    def _load_geojson_cached(geojson_path, mtime=0):
        """Memuat GeoJSON provinsi Indonesia (di-cache di memori)."""
        if os.path.exists(geojson_path):
            try:
                with open(geojson_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"type": "FeatureCollection", "features": []}

    def load_indonesia_geojson():
        geojson_path = "data/indonesia.geojson"
        mtime = _file_mtime(geojson_path)
        s_key = f"srv_geojson_{mtime}"
        if s_key not in st.session_state:
            st.session_state[s_key] = _load_geojson_cached(geojson_path, mtime=mtime)
        return st.session_state[s_key]
    
    def Survei_Nas():
        # Judul
        st.header("Hasil Survei Persepsi Perubahan Iklim di Indonesia")

        # Membaca file Excel untuk pie chart
        df4 = get_excel_data(file_path, sheet_name='Survei2', session_key="survei_nas")

        # # Filter data berdasarkan provinsi yang dipilih
        # df4_filtered = df4[df4['Provinsi'] == selected_provinsi]

        # # Konversi data ke DataFrame
        # df_jk = pd.DataFrame({'Jenis Kelamin': df4_filtered['Jenis Kelamin'], 'Jumlah': df4_filtered['Jumlah JK']})
        # df_umur = pd.DataFrame({'Umur': df4_filtered['Umur'], 'Jumlah': df4_filtered['Jumlah U']})
        # df_pekerjaan = pd.DataFrame({'Pekerjaan': df4_filtered['Pekerjaan'], 'Jumlah': df4_filtered['Jumlah Pk']})

        # Konversi data ke DataFrame
        df_kelamin = pd.DataFrame({'Jenis Kelamin': df4['Jenis Kelamin'], 'Jumlah': df4['Jumlah JK']})
        df_umur = pd.DataFrame({'Umur': df4['Umur'], 'Jumlah': df4['Jumlah U']})
        df_kerja = pd.DataFrame({'Pekerjaan': df4['Pekerjaan'], 'Jumlah': df4['Jumlah Pk']})

        # membuat 3 kolom sama lebar
        col = st.columns(3)
        with col[0]:
            # Membuat pie chart untuk Jenis Kelamin
            fig_kelamin = px.pie(df_kelamin, names='Jenis Kelamin', values='Jumlah', title='Persentase Jenis Kelamin',
                            width=430, height=430, color_discrete_sequence=px.colors.sequential.Blues_r)
            
            # update layout pie chart
            fig_kelamin.update_layout(
                title={
                    'text': 'Jenis Kelamin Responden',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Jenis Kelamin',
                    font=dict(size=12, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            # display chart
            st.plotly_chart(fig_kelamin, use_container_width=True)
            # pio.write_image(fig_jk, "hasil_survei_per_jeniskelamin_300dpi.png", format='png', scale=3)

        with col[1]:
            # Membuat pie chart untuk Umur
            fig_umur = px.pie(df_umur, names='Umur', values='Jumlah', title='Distribusi Umur',
                                width=440, height=440, color_discrete_sequence=px.colors.sequential.Blues_r)
            
            # Update layout pie chart
            fig_umur.update_layout(
                title={
                    'text': 'Umur Responden',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Umur',
                    font=dict(size=12, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            # display chart
            st.plotly_chart(fig_umur, use_container_width=True)
            # pio.write_image(fig_umur, "hasil_survei_per_umur_300dpi.png", format='png', scale=3)

        with col[2]:
            # Membuat pie chart untuk Pekerjaan
            fig_kerja = px.pie(df_kerja, names='Pekerjaan', values='Jumlah', title='Distribusi Pekerjaan',
                                    width=430, height=430, color_discrete_sequence=px.colors.sequential.Blues_r)
            
            # Update layout pie chart
            fig_kerja.update_layout(
                title={
                    'text': 'Jenis Pekerjaan Responden',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Pekerjaan',
                    font=dict(size=12, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=0,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            # display chart
            st.plotly_chart(fig_kerja, use_container_width=True)
            # pio.write_image(fig_pekerjaan, "hasil_survei_per_pekerjaan_300dpi.png", format='png', scale=3)

        # Mendapatkan daftar pertanyaan unik
        pertanyaan_list = df4['Pertanyaan'].unique()

        # Tampilkan selectbox untuk memilih pertanyaan
        selected_pertanyaan = st.selectbox("Pilih Pertanyaan", pertanyaan_list)

        # Filter data berdasarkan pertanyaan yang dipilih
        filtered_df4 = df4[df4['Pertanyaan'] == selected_pertanyaan]

        # Hitung jumlah responden untuk pertanyaan yang dipilih
        total_responden = filtered_df4['Jumlah'].sum()

        # Buat pie chart dari data yang difilter
        fig_pertanyaan = px.pie(filtered_df4, names='Jawaban', values='Jumlah', title=selected_pertanyaan,
                                width=600, height=600, color_discrete_sequence=px.colors.sequential.Reds_r)

        # update layout judul, legend
        fig_pertanyaan.update_layout(
                title={
                    'text' : f'Hasil Survei untuk pertanyaan :<br><i>{selected_pertanyaan[:55]}<br>{selected_pertanyaan[55:100]}<br>{selected_pertanyaan[100:]}</i>',
                    'x': 0.5,  
                    'y': 0.95,  # Posisi judul
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    # text='Kategori',
                    font=dict(size=14, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend dari sumbu y
                    xanchor='center',
                    yanchor='top'
                )
            )
        
        # membuat 3 kolom, dengan kolom 1 dan 2 kosong
        col = st.columns([1,3,1])
        with col[1]:
            # Tampilkan pie chart di Streamlit
            st.plotly_chart(fig_pertanyaan, use_container_width=True)

            # save high res
            # pio.write_image(fig_pertanyaan, "hasil_survei_per_pertanyaan_300dpi.png", format='png', scale=3)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''
                        Hasil survei persepsi perubahan iklim di indonesia yang disebarluaskan kepada masyarakat
                        menunjukkan bahwa dampak perubahan iklim sudah dirasakan oleh sebagian besar masyarakat.
                        Mereka juga berharap dapat lebih banyak informasi mengenai perubahan iklim,
                        untuk dapat melakukan aksi adaptasi dan mitigasi perubahan iklim.'''))
            st.caption(('''
                        Dalam rangka meningkatkan kualitas layanan Informasi Perubahan Iklim,
                        BMKG memohon kesediaan saudara/i untuk berpartisipasi mengisi kuesioner dibawah ini.
                        Untuk dapat meningkatkan layanan dan BMKG khususnya informasi perubahan iklim.
                        Atas kesediannya kami ucapkan terima kasih.'''))
            st.link_button("Link Survei", "https://forms.gle/cpibSFDXMYkqZDCi9")

        st.divider()

    def Survei_Prov():
        # Judul
        st.header("Survei Perubahan Iklim Per Provinsi")

        # load data
        df1 = get_excel_data(file_path, sheet_name='Survei-prov', session_key="survei_prov")  # Data untuk provinsi

        # Hitung jumlah responden per provinsi
        responden_per_provinsi = df1.groupby('Provinsi').size().reset_index(name='Jumlah Responden')

        # Load file GeoJSON (dari cache)
        geojson = load_indonesia_geojson()

        # Tambahkan provinsi yang tidak ada di GeoJSON dengan nilai 0
        geojson_provinces = [feature['properties']['state'] for feature in geojson['features']]
        missing_provinces = [province for province in geojson_provinces if province not in responden_per_provinsi['Provinsi'].values]
        missing_data = pd.DataFrame({'Provinsi': missing_provinces, 'Jumlah Responden': [0] * len(missing_provinces)})
        responden_per_provinsi = pd.concat([responden_per_provinsi, missing_data], ignore_index=True)

        # Tetapkan nilai minimum dan maksimum untuk kolom warna
        colormin = responden_per_provinsi['Jumlah Responden'].min()
        colormax = responden_per_provinsi['Jumlah Responden'].max()

        # Tema warna
        colorscale = 'Blues'

        # Tooltip untuk hover
        tooltip_template = (
            "<b>Provinsi:</b> %{location}<br>"
            "<b>Jumlah Responden:</b> %{z}<extra></extra>"
        )

        # Buat peta
        fig = go.Figure(
            data=go.Choropleth(
                geojson=geojson,
                locations=responden_per_provinsi['Provinsi'],  # Nama provinsi
                featureidkey="properties.state",  # Kunci GeoJSON untuk mencocokkan data
                z=responden_per_provinsi['Jumlah Responden'],  # Data untuk warna
                colorscale=colorscale,
                zmin=colormin,
                zmax=colormax,
                colorbar_title="Jumlah Responden",
                hovertemplate=tooltip_template,
                marker_line_color='black',  # Warna border provinsi
                marker_line_width=0.5,
            )
        )

        # Update tata letak
        fig.update_layout(
            title={
                'text': "Peta Jumlah Responden Survei Perubahan Iklim per Provinsi",
                'x': 0.5, 'y': 0.9,
                'xanchor': 'center', 'yanchor': 'top',
                'font': {'size': 16, 'family': 'Arial, sans-serif'}
            },
            height=600,
            geo=dict(
                fitbounds="locations",
                visible=False
            )
        )

        # Tampilkan peta di Streamlit
        st.plotly_chart(fig, use_container_width=True)

        # Tambahkan selectbox untuk memilih provinsi
        provinsi_options = df1['Provinsi'].unique()
        selected_provinsi = st.selectbox("Pilih Provinsi:", provinsi_options)

        # Filter data berdasarkan provinsi yang dipilih
        df1_filtered = df1[df1['Provinsi'] == selected_provinsi]

        # Menghitung jumlah masing-masing kategori untuk visualisasi pie chart
        df_jk = df1_filtered['Jenis Kelamin'].value_counts().reset_index()
        df_jk.columns = ['Jenis Kelamin', 'Jumlah']

        df_usia = df1_filtered['Usia'].value_counts().reset_index()
        df_usia.columns = ['Usia', 'Jumlah']

        df_pekerjaan = df1_filtered['Pekerjaan'].value_counts().reset_index()
        df_pekerjaan.columns = ['Pekerjaan', 'Jumlah']

        # per pertanyaan
        df_soal1 = df1_filtered['1. Apakah anda meyakini perubahan iklim sudah terjadi?'].value_counts().reset_index()
        df_soal1.columns = ['1. Apakah anda meyakini perubahan iklim sudah terjadi?', 'Jumlah']

        df_soal2 = df1_filtered['2. Menurut anda apa indikasi yang menunjukan terjadinya perubahan iklim?'].value_counts().reset_index()
        df_soal2.columns = ['2. Menurut anda apa indikasi yang menunjukan terjadinya perubahan iklim?', 'Jumlah']

        df_soal3 = df1_filtered['3. Apakah anda merasa khawatir perubahan iklim akan mempengaruhi kehidupan anda dan generasi selanjutnya?'].value_counts().reset_index()
        df_soal3.columns = ['3. Apakah anda merasa khawatir perubahan iklim akan mempengaruhi kehidupan anda dan generasi selanjutnya?', 'Jumlah']

        df_soal4 = df1_filtered['4. Apakah anda merasa sudah cukup mendapatkan informasi atau pengetahuan tentang adaptasi dan mitigasi perubahan iklim?'].value_counts().reset_index()
        df_soal4.columns = ['4. Apakah anda merasa sudah cukup mendapatkan informasi atau pengetahuan tentang adaptasi dan mitigasi perubahan iklim?', 'Jumlah']

        df_soal5 = df1_filtered['5. Apakah pemerintah perlu melakukan tindakan untuk mengendalikan perubahan iklim?'].value_counts().reset_index()
        df_soal5.columns = ['5. Apakah pemerintah perlu melakukan tindakan untuk mengendalikan perubahan iklim?', 'Jumlah']

        df_soal6 = df1_filtered['6. Apakah perubahan iklim mempengaruhi pengambilan keputusan penting untuk keluarga anda seperti mau bekerja dan tinggal dimana?'].value_counts().reset_index()
        df_soal6.columns = ['6. Apakah perubahan iklim mempengaruhi pengambilan keputusan penting untuk keluarga anda seperti mau bekerja dan tinggal dimana?', 'Jumlah']

        df_soal7 = df1_filtered['7. Menurut anda apakah transisi energi dari sumber energi fosil ke sumber energi ramah lingkungan penting dilakukan untuk adaptasi dan mitigasi perubahan iklim?'].value_counts().reset_index()
        df_soal7.columns = ['7. Menurut anda apakah transisi energi dari sumber energi fosil ke sumber energi ramah lingkungan penting dilakukan untuk adaptasi dan mitigasi perubahan iklim?', 'Jumlah']

        # kolom
        col = st.columns(3)
        with col[0]:
            # Membuat pie chart untuk Jenis Kelamin
            fig_jk = px.pie(df_jk, names='Jenis Kelamin', values='Jumlah', title='Jenis Kelamin Responden',
                            width=450, height=450, color_discrete_sequence=px.colors.sequential.Blues_r)
            # update layout pie chart
            fig_jk.update_layout(
                title={
                    'text': f'Jenis Kelamin Responden<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Jenis Kelamin',
                    font=dict(size=12, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            st.plotly_chart(fig_jk, use_container_width=True)
        with col[1]:
            # Membuat pie chart untuk Usia
            fig_usia = px.pie(df_usia, names='Usia', values='Jumlah', title='Usia Responden',
                                width=450, height=450, color_discrete_sequence=px.colors.sequential.Blues_r)
            # update layout pie chart
            fig_usia.update_layout(
                title={
                    'text': f'Usia Responden<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Jenis Kelamin',
                    font=dict(size=12, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            st.plotly_chart(fig_usia, use_container_width=True)
        with col[2]:
            # Membuat pie chart untuk Pekerjaan
            fig_pekerjaan = px.pie(df_pekerjaan, names='Pekerjaan', values='Jumlah', title='Pekerjaan Responden',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Blues_r)
            # update layout pie chart
            fig_pekerjaan.update_layout(
                title={
                    'text': f'Pekerjaan Responden<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=16),
                legend_title=dict(
                    text='Jenis Kelamin',
                    font=dict(size=12, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.5,
                    y=-0.1,  # Posisi legend
                    xanchor='center',
                    yanchor='top'
                )
            )
            st.plotly_chart(fig_pekerjaan, use_container_width=True)
        
        col = st.columns(4)
        with col[0]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal1 = px.pie(df_soal1, names='1. Apakah anda meyakini perubahan iklim sudah terjadi?', values='Jumlah', title='Pertanyaan 1',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal1.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 1<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal1, use_container_width=True)

        with col[1]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal2 = px.pie(df_soal2, names='2. Menurut anda apa indikasi yang menunjukan terjadinya perubahan iklim?', values='Jumlah', title='Pertanyaan 2',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal2.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 2<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal2, use_container_width=True)

        with col[2]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal3 = px.pie(df_soal3, names='3. Apakah anda merasa khawatir perubahan iklim akan mempengaruhi kehidupan anda dan generasi selanjutnya?', values='Jumlah', title='Pertanyaan 3',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal3.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 3<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal3, use_container_width=True)

        with col[3]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal4 = px.pie(df_soal4, names='4. Apakah anda merasa sudah cukup mendapatkan informasi atau pengetahuan tentang adaptasi dan mitigasi perubahan iklim?', values='Jumlah', title='Pertanyaan 3',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal4.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 4<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal4, use_container_width=True)

        col = st.columns(3)
        with col[0]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal5 = px.pie(df_soal5, names='5. Apakah pemerintah perlu melakukan tindakan untuk mengendalikan perubahan iklim?', values='Jumlah', title='Pertanyaan 3',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal5.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 5<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal5, use_container_width=True)

        with col[1]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal6 = px.pie(df_soal6, names='6. Apakah perubahan iklim mempengaruhi pengambilan keputusan penting untuk keluarga anda seperti mau bekerja dan tinggal dimana?', values='Jumlah', title='Pertanyaan 3',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal6.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 6<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal6, use_container_width=True)

        with col[2]:
            # Membuat pie chart untuk Pekerjaan
            fig_soal7 = px.pie(df_soal7, names='7. Menurut anda apakah transisi energi dari sumber energi fosil ke sumber energi ramah lingkungan penting dilakukan untuk adaptasi dan mitigasi perubahan iklim?', values='Jumlah', title='Pertanyaan 3',
                                    width=450, height=450, color_discrete_sequence=px.colors.sequential.Reds_r)
            # update layout pie chart
            fig_soal7.update_layout(
                title={
                    'text': f'Jawaban untuk Pertanyaan 7<br>di {selected_provinsi}',
                    'x': 0.5,  # posisi judul
                    'y': 0.9,  
                    'xanchor': 'center',
                    'yanchor': 'top'
                },
                # margin={"b":50},
                title_font=dict(size=14),
                legend_title=dict(
                    text='Jawaban',
                    font=dict(size=10, family='Calibri, sans-serif')
                ),
                legend=dict(
                    orientation='h',
                    x=0.2,
                    y=-0.2,  # Posisi legend
                    xanchor='left',
                    yanchor='top',
                    font=dict(size=8)  # Mengatur ukuran font item legend
                )
            )
            st.plotly_chart(fig_soal7, use_container_width=True)

        # # Load file Indonesia geojson
        # geojson_path = "data/indonesia.geojson"
        # with open(geojson_path) as f:
        #     geojson = json.load(f)

        # Judul
        st.subheader("Peta Sebaran Survei Persepsi Publik Terhadap Perubahan Iklim")

        # Extract kolom provinsi sebagai komponen unik
        provinsi_unique = df1['Provinsi'].unique()

        # Pilih pertanyaan yang ingin dianalisis
        questions = df1.columns[4:]  # Pilih kolom mulai dari pertanyaan pertama
        selected_question = st.selectbox("Pilih Pertanyaan", questions, key='persepsi')

        # Pilih jawaban spesifik yang ingin dianalisis
        unique_answers = df1[selected_question].unique()
        selected_answer = st.selectbox("Pilih Jawaban", unique_answers, key='publik')

        # Hitung jumlah jawaban per provinsi untuk jawaban yang dipilih
        filtered_data = df1[df1[selected_question] == selected_answer]
        summary_data = filtered_data.groupby('Provinsi').size().reset_index(name='Jumlah')

        # Hitung total jawaban per provinsi untuk semua jawaban
        total_responses_per_province = df1.groupby('Provinsi').size().reset_index(name='Total_Jawaban')

        # Gabungkan data jawaban yang dipilih dengan total jawaban per provinsi
        summary_data = pd.merge(summary_data, total_responses_per_province, on='Provinsi')

        # Hitung persentase jawaban yang dipilih dibandingkan dengan total jawaban per provinsi
        summary_data['Persentase'] = (summary_data['Jumlah'] / summary_data['Total_Jawaban']) * 100

        # Pastikan semua provinsi dari GeoJSON ada dalam data kita
        geojson_provinces = [feature['properties']['state'] for feature in geojson['features']]

        # Tambahkan provinsi yang tidak ada di summary_data dengan nilai 0
        missing_provinces = [province for province in geojson_provinces if province not in summary_data['Provinsi'].values]
        missing_data = pd.DataFrame({'Provinsi': missing_provinces, 'Jumlah': [0] * len(missing_provinces), 'Total_Jawaban': [0] * len(missing_provinces), 'Persentase': [0] * len(missing_provinces)})
        summary_data = pd.concat([summary_data, missing_data], ignore_index=True)

        # # Warna minimum dan maksimum untuk persentase
        # colormin = summary_data['Persentase'].min()
        # colormax = summary_data['Persentase'].max()

        # Total jawaban
        total_answer = summary_data['Jumlah'].sum()

        # Tetapkan zmin dan zmax ke 0 dan 100 untuk persentase
        colormin = 0
        colormax = 100

        # Memilih tema warna
        colorscale_options = ['rdylbu', 'rdylgn','rdylbu_r', 'rdylgn_r']
        selected_colorscale = st.selectbox("Pilih Tema Warna", colorscale_options)

        # Total jawaban
        total_answer = summary_data['Jumlah'].sum()

        # Membuat tooltip
        tooltip_template = (
            "<b>Provinsi:</b> %{location}<br>"
            "<b>Persentase:</b> %{z:.2f}%<extra></extra>"
        )

        # Membuat peta dengan persentase
        fig = go.Figure(
            data=go.Choropleth(
                geojson=geojson,
                locations=summary_data['Provinsi'],  # Nama provinsi
                featureidkey="properties.state",  # Kunci GeoJSON untuk mencocokkan data
                z=summary_data['Persentase'],  # Data untuk warna dalam persentase
                colorscale=selected_colorscale,
                zmin=colormin,
                zmax=colormax,
                colorbar_title="Persentase",
                hoverinfo="location+z",
                hovertemplate=tooltip_template,
                marker_line_color='black',  # Warna border provinsi
                marker_line_width=0.5,
                showscale=True,
                coloraxis=None,
                text=summary_data['Persentase']
            )
        )

        # Update layout seperti judul dan ukuran
        fig.update_layout(
            title={
                'text': f"Persentase Responden dengan Jawaban '{selected_answer}' pada pertanyaan<br>{selected_question[:90]}<br>{selected_question[90:]}",
                'x':0.5, 'y':0.9,
                'xanchor':'center', 'yanchor':'top',
                'font':{'size':16,'family':'Arial, sans-serif'}
            },
            height=600,
            geo=dict(
                fitbounds="locations",
                visible=False
            )
        )

        # Menambahkan trace untuk provinsi dengan jumlah 0, diwarnai abu-abu
        fig.add_trace(
            go.Choropleth(
                geojson=geojson,
                locations=summary_data[summary_data['Jumlah'] == 0]['Provinsi'],  # Nama provinsi dengan nilai 0
                featureidkey="properties.state",  # Kunci GeoJSON untuk mencocokkan data
                z=summary_data[summary_data['Jumlah'] == 0]['Persentase'],  # Data untuk warna
                colorscale=[[0, "lightgray"], [1, "gray"]],
                showscale=False,  # Tidak menampilkan colorbar
                hoverinfo="location+z",
                marker_line_color='black',  # Warna border provinsi
                marker_line_width=0.5
            )
        )

        # Menambah keterangan tambahan pada peta
        fig.add_annotation(
            text=f"Total jawaban '{selected_answer}' di seluruh Indonesia adalah {total_answer} responden",
            xref="paper", yref="paper",
            x=0.5, y=0,  # Posisi keterangan tambahan
            showarrow=False,
            font=dict(
                size=14,
                color="black"
            ),
            xanchor='center'
        )

        # Tampilkan peta
        st.plotly_chart(fig, use_container_width=True)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''**Sebaran peta di atas** menunjukkan hasil survei persepsi publik terhadap
                        informasi perubahan iklim pada masing-masing provinsi. Hasil survei menunjukkan
                        bahwa kebutuhan masyarakat terhadap informasi perubahan iklim sangat penting dan
                        berharap bahwa informasi perubahan iklim lebih masif lagi disampaikan kepada
                        masyarakat agar pemahaman masyarakat mengenai perubahan iklim
                        semakin meningkat.'''))
        
    # option menu pada sidebar
    with st.sidebar:
        selected_option = option_menu("Survei Perubahan Iklim", ["Survei Nasional", "Survei Provinsi"], 
            icons=['files', 'map'], 
            menu_icon="cast", default_index=0, orientation="vertical",
            styles={
                "container": {"padding": "0!important", "background-color": "#fafafa"},  # {"padding": "0", "margin-top": "0px"} Menghapus padding dan menambah margin atas
                "icon": {"color": "black", "font-size": "20px"}, 
                # "nav-item": {"padding": "5px 0"},  # Menambahkan padding ke item daftar
                "nav-link": {"font-size": "12px", "text-align": "left", "margin": "0", "--hover-color": "#ededed"},
                "nav-link-selected": {"background-color": "#029118"},  # Menyesuaikan tampilan opsi yang dipilih
                "menu-title": {"font-size": "16px", "font-weight": "bold"},
            })

    # display yg muncul apabila memilih menu sesuai definisi menu
    if selected_option == "Survei Nasional":
        Survei_Nas()
    elif selected_option == "Survei Provinsi":
        Survei_Prov()
            
        # tombol logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')

else:
    st.stop()