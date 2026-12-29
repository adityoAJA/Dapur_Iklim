import streamlit as st
import pandas as pd
import os
import fitz
from PIL import Image, ImageOps
from io import BytesIO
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

# Membaca file CSS
if os.path.exists("data/style_new.css"):
    with open("data/style_new.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
elif os.path.exists("data/style.css"):
    with open("data/style.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

st.logo('media/logo-new-ok.png') # logo pada sidebar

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
    # log_user_access(name)
    st.write(f'Halo *{name}*, Selamat Datang')
    logout_placeholder = st.sidebar.empty()
    
    # fungsi display publikasi
    def display_Publikasi():
        # Lazy selector agar tidak mengeksekusi kedua tab bersamaan
        active_arsip = st.radio("Pilih Kategori:", ["Arsip Publikasi", "Arsip Dataset"], horizontal=True, key="arsip_tab_radio")

        @st.cache_data(ttl=300)
        def list_nc_files(directory):
            if os.path.exists(directory):
                return sorted([f for f in os.listdir(directory) if f.endswith('.nc')])
            return []
        # fungsi untuk menyesuaikan ukuran gambar
        def resize_image(image, size):
            return image.resize(size, Image.BICUBIC)
            
        # Function untuk menambahkan border / frame gambar
        def add_border(image, border_size, color):
            return ImageOps.expand(image, border=border_size, fill=color)

        # fungsi extrak gambar cover pdf (di-cache agar cepat)
        @st.cache_data
        def extract_cover_image_bytes(pdf_path):
            try:
                pdf_document = fitz.open(pdf_path)
                page = pdf_document.load_page(0)  # Extrak halaman pertama
                pix = page.get_pixmap()
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                img = add_border(img, border_size=2, color='blue')
                img = resize_image(img, (300, 200))
                img_byte_arr = BytesIO()
                img.save(img_byte_arr, format='PNG')
                return img_byte_arr.getvalue()
            except Exception as e:
                st.error(f"Gagal mengektrak gambar dari pdf {pdf_path}: {e}")
                return None

        if active_arsip == "Arsip Publikasi":
            # daftar file pdf
            pdf_files = [
                    {"label": "Atlas Proyeksi Perubahan Iklim Tahun 2025",
                    "file": "Atlas_Proyeksi_Perubahan_Iklim_2025.pdf"},
                    {"label": "Buku Fakta dan Persepsi Perubahan Iklim Nasional",
                    "file": "Buku_Fakta_Perubahan_Iklim_2024.pdf"},
                    {"label": "Atlas Proyeksi Iklim Wilayah Pulau Jawa",
                    "file": "Atlas_Proyeksi_Iklim_Wilayah_Pulau_Jawa.pdf"},
                    {"label": "Atlas Proyeksi Iklim Wilayah Kalimantan",
                    "file": "Atlas_Proyeksi_Iklim_Wilayah_Kalimantan.pdf"},
                    {"label": "Atlas Proyeksi Bencana Hidrometeorologi - Longsor",
                    "file": "Atlas_Proyeksi_Bencana_Hidrometeorologi_Longsor.pdf"},
                    {"label": "Atlas Proyeksi Iklim Indonesia edisi 2019",
                    "file": "Atlas_Proyeksi_Iklim_Indonesia_edisi_2019.pdf"},
                    {"label": "Atlas Proyeksi Iklim Indonesia edisi 2015",
                    "file": "Atlas_Proyeksi_Iklim_Indonesia_edisi_2015.pdf"},
                    {"label": "Atlas Proyeksi Iklim Wilayah Maluku-Papua",
                    "file": "Atlas_Proyeksi_Iklim_Wilayah_Maluku_Papua.pdf"},
                    {"label": "Atlas Proyeksi Iklim Wilayah Sulawesi",
                    "file": "Atlas_Proyeksi_Iklim_Wilayah_Sulawesi.pdf"},
                    {"label": "Atlas Proyeksi Produksi Padi di Pulau Jawa",
                    "file": "Atlas_Proyeksi_Produksi_Padi_di_Pulau_Jawa.pdf"},
                    {"label": "Atlas Proyeksi Produksi Padi di Pulau Sumatera Bagian Utara",
                    "file": "Atlas_Proyeksi_Produksi_Padi_di_Pulau_Sumatera_Bagian_Utara.pdf"},
                    {"label": "Atlas Proyeksi Bencana Hidrometeorologi - Potensi Banjir",
                    "file": "Atlas_Proyeksi_Bencana_Hidrometeorologi_Potensi_Banjir.pdf"},
                    {"label": "Atlas Proyeksi Bencana Hidrometeorologi - Kekeringan Meteorologis",
                    "file": "Atlas_Proyeksi_Bencana_Hidrometeorologi_Kekeringan_Meteorologis.pdf"},
                ]

            # direktori
            base_dir = "arsip/"
            cover_image_size = (300, 200)  # Sesuaikan ukuran cover

            # judul
            st.header("Daftar Publikasi Perubahan Iklim")

            # memilih file pdf
            selected_pdf = st.selectbox("Pilih Publikasi", [pdf["label"] for pdf in pdf_files])
            selected_file = next(p["file"] for p in pdf_files if p["label"] == selected_pdf)
            selected_pdf_path = os.path.join(base_dir, selected_file)

            # Extrak gambar cover dari PDF terpilih (menggunakan cache)
            img_byte_arr = extract_cover_image_bytes(selected_pdf_path)

            if img_byte_arr:
                    # Display cover dan tombol download
                    cols = st.columns([0.6,0.2,0.2])
        
                    with cols[0]:
                        st.image(img_byte_arr, use_column_width=True)
                        with open(selected_pdf_path, "rb") as file:
                            st.download_button(
                                label=f"Download {selected_pdf}",
                                data=file,
                                file_name=f"{selected_pdf}.pdf",
                                mime="application/pdf"
                            )

                    # membuat narasi dalam keterangan
                    with st.expander(":blue-background[Keterangan :]"):
                        st.caption(('''**Proyeksi iklim** adalah prediksi mengenai bagaimana iklim di masa depan mungkin berubah
                                    berdasarkan berbagai skenario emisi gas rumah kaca dan faktor lainnya. 
                                    Proyeksi ini dibuat menggunakan model iklim yang kompleks yang mempertimbangkan berbagai variabel seperti suhu,
                                    curah hujan, angin, dan kelembaban'''))
                        st.caption("**Skenario Iklim :**")
                        st.caption(('''**RCP (Representative Concentration Pathways)** adalah skenario yang menggambarkan berbagai
                                    jalur konsentrasi gas rumah kaca di masa depan,
                                    mulai dari skenario mitigasi yang kuat (RCP2.6) hingga skenario emisi tinggi (RCP8.5).'''))
                        st.caption(('''**SSP (Shared Socioeconomic Pathways)** adalah skenario yang mempertimbangkan faktor sosial ekonomi
                                    seperti pertumbuhan populasi, urbanisasi, dan perkembangan teknologi yang dapat mempengaruhi emisi dan
                                    kemampuan adaptasi mulai dari skenario terbaik (SSP1) hingga skenario terburuk (SSP5)'''))
        elif active_arsip == "Arsip Dataset":
            Dataset = st.selectbox("Pilih Dataset", ["Proyeksi CMIP5","Proyeksi CMIP6", "Prediksi Suhu Udara"])
            if Dataset == "Proyeksi CMIP5":
                # Direktori file dengan fallback cerdas
                candidate_dirs = [
                    "output/CMIP5_masked_new",
                    "data/CMIP5_masked_new",
                    "data/CMIP5",
                    "output/CMIP5",
                ]
                nc_files_directory = "data/CMIP5"
                nc_files = []
                for c_dir in candidate_dirs:
                    nc_files = list_nc_files(c_dir)
                    if nc_files:
                        nc_files_directory = c_dir
                        break

                # membuat dataframe / tabel dengan 2 kolom
                nc_files_df = pd.DataFrame({
                    'File Name': nc_files,
                    'Download': [False] * len(nc_files)
                })

                # memulai indeks baris dari angka 1
                nc_files_df.index = pd.RangeIndex(start=1, stop=len(nc_files_df) + 1, step=1)

                # judul
                st.header("Daftar Dataset Proyeksi Perubahan Iklim")

                # menampilkan daftar file dalam tabel
                selected_files = st.data_editor(
                            nc_files_df,
                            height=500,
                            width=700
                        )

                # membuat narasi dalam keterangan
                with st.expander(":blue-background[Keterangan :]"):
                    st.caption("*Silahkan pilih daftar file di atas untuk mendownload file.*")
                    st.caption("*Klik tombol di bawah untuk menyimpan.*")
                    st.caption("**Deskripsi Indeks :**")
                    st.caption(('''**CDD** (Hari Kering Berturut-turut)-RCP45,
                                **CDD** (Hari Kering Berturut-turut)-RCP85,
                                **CWD** (Hari Basah Berturut-turut)-RCP45,
                                **CWD** (Hari Basah Berturut-turut)-RCP85,
                                **PRCPTOT** (Total Curah Hujan)-RCP45,
                                **PRCPTOT** (Total Curah Hujan)-RCP85,
                                **R50mm** (Jumlah Hari Saat Curah Hujan 50mm)-RCP45,
                                **R50mm** (Jumlah Hari Saat Curah Hujan 50mm)-RCP85,
                                **R100mm** (Jumlah Hari Saat Curah Hujan 100mm)-RCP45,
                                **R100mm** (Jumlah Hari Saat Curah Hujan 100mm)-RCP85,
                                **R150mm** (Jumlah Hari Saat Curah Hujan 150mm)-RCP45,
                                **R150mm** (Jumlah Hari Saat Curah Hujan 150mm)-RCP85,
                                **Rx1day** (Jumlah Maksimum Curah Hujan Satu Hari)-RCP45,
                                **Rx1day** (Jumlah Maksimum Curah Hujan Satu Hari)-RCP85,
                                **Rx5day** (Jumlah Maksimum Curah Hujan 5 Hari)-RCP45,
                                **Rx5day** (Jumlah Maksimum Curah Hujan 5 Hari)-RCP85,
                                **SDII** (Total Curah Hujan dibagi Hari Hujan)-RCP45,
                                **SDII** (Total Curah Hujan dibagi Hari Hujan)-RCP85,
                                **R00mm** (Jumlah Hari Saat Curah Hujan 00mm)-RCP45,
                                **R00mm** (Jumlah Hari Saat Curah Hujan 00mm)-RCP85,
                                **R01mm** (Jumlah Hari Saat Curah Hujan 01mm)-RCP45,
                                **R01mm** (Jumlah Hari Saat Curah Hujan 01mm)-RCP85,
                                **R50mm_R01mm** (Jumlah Hari Saat Curah Hujan 50mm per 01mm)-RCP45,
                                **R50mm_R01mm** (Jumlah Hari Saat Curah Hujan 50mm per 01mm)-RCP85.'''))
                    st.caption("**Deskripsi Waktu :**")
                    st.caption(('''**annual** (periode tahunan), **seasonal** (periode musiman), **monthly** (periode bulanan)'''))
                    st.caption("**Deskripsi Satuan :**")
                    st.caption(('''**deltapercent** (dalam satuan persen %), **deltaunit** (dalam satuan; curah hujan (mm), suhu udara (°C))'''))

                # memunculkan tombol download sesuai file yang terpilih
                for file_name in selected_files['File Name']:
                    if selected_files.loc[selected_files['File Name'] == file_name, 'Download'].values[0]:
                        file_path = os.path.join(nc_files_directory, file_name)
                        with open(file_path, "rb") as file:
                            file_content = file.read()
                            
                        st.download_button(
                                label=f"Download {file_name}",
                                data=file_content,
                                file_name=file_name,
                                mime="application/x-netcdf"
                        )

            elif Dataset == "Proyeksi CMIP6":
                # Direktori file
                nc_files_directory = "Nex-GDDP/Mean"

                # daftar semua file netcdf pada direktori (cached)
                nc_files = list_nc_files(nc_files_directory)

                # membuat dataframe / tabel dengan 2 kolom
                nc_files_df = pd.DataFrame({
                    'File Name': nc_files,
                    'Download': [False] * len(nc_files)
                })

                # memulai indeks baris dari angka 1
                nc_files_df.index = pd.RangeIndex(start=1, stop=len(nc_files_df) + 1, step=1)

                # judul
                st.header("Daftar Dataset Proyeksi Perubahan Iklim")

                # menampilkan daftar file dalam tabel
                selected_files = st.data_editor(
                            nc_files_df,
                            height=500,
                            width=700
                        )

                # membuat narasi dalam keterangan
                with st.expander(":blue-background[Keterangan :]"):
                    st.caption("*Silahkan pilih daftar file di atas untuk mendownload file.*")
                    st.caption("*Klik tombol di bawah untuk menyimpan.*")
                    st.caption("**Deskripsi Indeks :**")
                    st.caption(('''**CDD** (Hari Kering Berturut-turut),
                                **CWD** (Hari Basah Berturut-turut),
                                **FH50** (Fraksi Hujan diatas 50mm),
                                **PRCPTOT** (Total Curah Hujan),
                                **R50** (Jumlah Hari Saat Curah Hujan diatas 50mm),
                                **R95P** (Jumlah Curah Hujan Persentil 95),
                                **R95PTOT** (Perbandingan Curah Hujan Persentil 95 dengan Total Curah Hujan),
                                **R99P** (Jumlah Curah Hujan Persentil 99),
                                **R99PTOT** (Perbandingan Curah Hujan Persentil 99 dengan Total Curah Hujan),
                                **RR** (Jumlah Hari Hujan),
                                **Rx1day** (Jumlah Maksimum Curah Hujan Sehari),
                                **Rx5day** (Jumlah Maksimum Curah Hujan 5 Hari),
                                **Rx7day** (Jumlah Maksimum Curah Hujan 7 Hari),
                                **Rx10day** (Jumlah Maksimum Curah Hujan 10 Hari),
                                **SDII** (Jumlah Total Curah Hujan dibagi Hari Hujan),
                                **DTR** (Selisih Suhu Udara Harian),
                                **ETR** (Selisih Suhu Udara Ekstrim),
                                **TMm** (Suhu Udara Rata-Rata Absolut),
                                **TMn** (Suhu Udara Rata-Rata Terkecil),
                                **TMx** (Suhu Udara Rata-Rata Terbesar),
                                **TNm** (Suhu Udara Minimum Rata-Rata),
                                **TNn** (Suhu Udara Minimum Absolut),
                                **TNx** (Suhu Udara Minimum Terbesar),
                                **TXm** (Suhu Udara Maksimum Rata-Rata),
                                **TXn** (Suhu Udara Maksimum Terkecil),
                                **TXx** (Suhu Udara Maksimum Absolut).
                                '''))
                    st.caption("**Deskripsi Waktu :**")
                    st.caption(('''**annual** (periode tahunan), **seasonal** (periode musiman)'''))
                    st.caption("**Deskripsi Skenario :**")
                    st.caption(('''**SSP245** (skenario menengah), **SSP370** (skenario cukup tinggi), **SSP585** (skenario tinggi)'''))
                    st.caption("**Deskripsi Satuan :**")
                    st.caption(('''**DELTA** (dalam satuan persen (%)), **MEAN** (merupakan ensemble mean/rata-rata)'''))

                # memunculkan tombol download sesuai file yang terpilih
                for file_name in selected_files['File Name']:
                    if selected_files.loc[selected_files['File Name'] == file_name, 'Download'].values[0]:
                        file_path = os.path.join(nc_files_directory, file_name)
                        with open(file_path, "rb") as file:
                            file_content = file.read()
                            
                        st.download_button(
                                label=f"Download {file_name}",
                                data=file_content,
                                file_name=file_name,
                                mime="application/x-netcdf"
                        )

            else:
                # Direktori file
                nc_files_directory = "data/Prediksi"

                # daftar semua file netcdf pada direktori (cached & aman jika folder belum ada)
                nc_files = list_nc_files(nc_files_directory)
                if not nc_files:
                    st.info("Folder dataset `data/Prediksi` belum tersedia atau kosong.")

                # membuat dataframe / tabel dengan 2 kolom
                nc_files_df = pd.DataFrame({
                    'File Name': nc_files,
                    'Download': [False] * len(nc_files)
                })

                # memulai indeks baris dari angka 1
                nc_files_df.index = pd.RangeIndex(start=1, stop=len(nc_files_df) + 1, step=1)

                # judul
                st.header("Dataset Prediksi Suhu Udara Bulanan")

                # menampilkan daftar file dalam tabel
                selected_files = st.data_editor(
                            nc_files_df,
                            height=100,
                            width=700
                        )

                # membuat narasi dalam keterangan
                with st.expander(":blue-background[Keterangan :]"):
                    st.caption("*Silahkan pilih daftar file di atas untuk mendownload file.*")
                    st.caption("*Klik tombol di bawah untuk menyimpan.*")
                    st.caption("**Deskripsi :**")
                    st.caption(('''Dataset ini merupakan data **EKSPERIMENTAL** dan belum menjadi data **OPERASIONAL**.'''))
                    st.caption(('''Dataset ini diolah menggunakan metode Deep Learning yaitu CNN-LSTM dengan data inputan adalah data Blending Suhu Bulanan dengan parameter Suhu Udara Rata-Rata, Suhu Udara Maksimum, dan Suhu Udara Minimum periode 1991-2024.
                    Selain itu, ditambahkan data Reanalysis untuk parameter Radiasi Matahari dan Topografi dengan resolusi dan periode yang sama dengan data Blending Suhu Bulanan.
                    Karena data inputan berakhir di Desember 2024, maka prediksi yang dikeluarkan adalah untuk 24 bulan ke depan mulai Januari 2025 - Desember 2026.'''))

                # memunculkan tombol download sesuai file yang terpilih
                for file_name in selected_files['File Name']:
                    if selected_files.loc[selected_files['File Name'] == file_name, 'Download'].values[0]:
                        file_path = os.path.join(nc_files_directory, file_name)
                        with open(file_path, "rb") as file:
                            file_content = file.read()
                            
                        st.download_button(
                                label=f"Download {file_name}",
                                data=file_content,
                                file_name=file_name,
                                mime="application/x-netcdf"
                        )

    # fungsi display
    def display_Dokumentasi():
        # judul tab
        st.subheader("Dokumentasi Survei Kenaikan Muka Laut di Semarang")
        # tampilkan video langsung dari path (streaming tanpa memuat 113 MB ke RAM)
        if os.path.exists('media/overview.mp4'):
            st.video('media/overview.mp4', start_time=1)
        elif os.path.exists('data/overview.mp4'):
            st.video('data/overview.mp4', start_time=1)

        st.markdown("#### Galeri Foto Kegiatan Survei di Semarang")
        if True:
            # membuat 3 kolom untuk foto
            col = st.columns([2,2,2], gap='medium')
            with col[0]:
                st.image("media/overview1.jpg", caption="Transportasi menuju kantor PP Morodemak", width=320)
            with col[1]:
                st.image("media/overview2.jpg", caption="Suasana sekitar kantor PP Morodemak", width=320)
            with col[2]:
                st.image("media/overview3.jpg", caption="Pada siang hari air laut sudah menutupi akses jalan", width=320)
            # membuat 2 kolom untuk foto
            col = st.columns([1,2,2,1], gap='medium')
            with col[1]:
                st.image("media/overview4.jpg", caption="Perjalanan menuju kantor PP Morodemak", width=320)
            with col[2]:
                st.image("media/overview5.jpg", caption="Kondisi kantor PP Morodemak", width=320)

        # membuat narasi dalam keterangan
        with st.expander(":blue-background[Keterangan :]"):
            st.caption(('''Kegiatan kunjungan lapangan ini bertujuan untuk melakukan Koordinasi dan
                        wawancara kepada masyarakat terdampak terkait fenomena kenaikan muka air laut
                          yang terjadi di Pesisir Utara Jawa Tengah seperti di Wilayah Demak.'''))
            st.caption(('''**Kenaikan muka air laut** adalah salah satu konsekuensi utama dari perubahan iklim,
                        Dengan memahami hubungan antara perubahan iklim dan kenaikan muka air laut,
                        kita dapat lebih baik dalam mempersiapkan dan mengurangi dampak dari fenomena ini.'''))

    # option menu pada sidebar
    with st.sidebar:
        selected_option = option_menu("Arsip dan Dokumentasi", ["Arsip dan Dataset", "Dokumentasi Kegiatan Survei"], 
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
    if selected_option == "Arsip dan Dataset":
        display_Publikasi()
    elif selected_option == "Dokumentasi Kegiatan Survei":
        display_Dokumentasi()

    # tombol logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')

else:
    st.stop()