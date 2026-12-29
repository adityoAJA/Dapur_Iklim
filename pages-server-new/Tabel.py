import os
import json
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from st_pages import show_pages, Page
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

# Caching Data Glosarium (mtime-aware)
def _file_mtime(path):
    try:
        return os.path.getmtime(path) if os.path.exists(path) else 0
    except Exception:
        return 0

@st.cache_data
def _load_glossary_cached(path, mtime=0):
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as file:
                return json.load(file)
        except Exception:
            pass
    return {'intents': []}

def load_glossary_data():
    path = 'data/tabel.json'
    mtime = _file_mtime(path)
    s_key = f"tbl_glossary_{mtime}"
    if s_key not in st.session_state:
        st.session_state[s_key] = _load_glossary_cached(path, mtime=mtime)
    return st.session_state[s_key]

data = load_glossary_data()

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

    def display_Tools():
        active_tool = st.radio("Pilih Utilitas:", ['samudra-ai', 'GUI Anomali Suhu'], horizontal=True, key="tools_subtab")
        if active_tool == 'samudra-ai':
            col = st.columns((8,1), gap='small')
            with col[1]:
                st.write('')
                st.image('media/Logo_BMKG_(2010).png', width=50)
            with col[0]:
                st.title('Samudra-ai Python Package Index')

            st.divider()

            col1,col2 = st.columns([0.68,0.32])
            with col1:
                st.markdown('''Samudra-ai memanfaatkan teknologi kecerdasan buatan (AI) yang dirancang khusus untuk melakukan pengolahan data model iklim global (GCM)
                            dengan berbagai jenis variabel seperti curah hujan, suhu udara, tinggi muka laut, suhu permukaan laut dan sebagainya. Tujuannya adalah untuk
                            menyediakan serangkaian tools yang mudah digunakan dan diaplikasikan bagi rekan-rekan UPT BMKG di Provinsi masing-masing untuk melakukan koreksi bias
                            dan juga downscaling data GCM berdasarkan data observasi referensinya.''')
            with col2:
                st.info('''Nama **samudra-ai** diambil dari kata samudra yang berarti lautan, karena data awal yang digunakan untuk
                        membangun library ini adalah data laut seperti tinggi muka laut dan suhu laut.''')
                
            st.markdown(''' ''')

            # video_file = open('data/Samudra-pypi.mp4', 'rb')
            # video_bytes = video_file.read()
            # st.video(video_bytes, loop=True, autoplay=True, muted=True)
            st.image('media/Samudra-pypi.png', caption='Libray samudra-ai pada Python Packages Index (pypi)')

            st.markdown(''' ''')
            st.markdown('''Libray samudra-ai berbasis deep learning, dengan menggunakan model Convolutional Neural Network (CNN) yang dikombinasikan dengan
                        Long Short-Term Memory (LSTM) menggunakan platform TensorFlow. Library ini mempunyai 2 model deep learning yaitu model Hybrid CNN-LSTM
                        dan model ConvLSTM2D, berikut adalah perbedaan dari kedua model tersebut.''')
            
            col1,col2 = st.columns([0.5,0.5])
            with col1:
                st.success('1. Model Hybrid CNN-LSTM')
                st.info('''Model deep learning ini bekerja dengan cara memisahkan antara proses ekstraksi spasial dan temporal. CNN mengekstrak pola spasial lebih dulu
                        dari data gambar/piksel/grid (misalnya pola curah hujan pada data grid GCM), lalu hasil ekstraksi tersebut diberikan ke LSTM untuk menganalisis
                        hubungan temporal antar waktu. Keunggulannya adalah arsitektur ini fleksibel dan modular, sehingga kita bisa bebas merancang CNN dan LSTM secara terpisah.
                        Namun, ada potensi hilangnya detail spasial ketika data dari CNN diratakan sebelum masuk ke LSTM.''')

            with col2:
                st.success('2. Model ConvLSTM2D')
                st.info('''Model deep learning ini bekerja dengan cara menggabungkan pemrosesan spasial dan temporal dalam satu langkah.
                        Konvolusi diterapkan langsung dalam sel LSTM, sehingga setiap langkah waktu tetap mempertahankan informasi spasial.
                        Hal ini membuat ConvLSTM2D sangat kuat dalam menangkap dinamika spatio-temporal yang kompleks, seperti pola pergerakan awan
                        atau pola curah hujan. Kelemahannya adalah lebih berat secara komputasi dibandingkan CNN-LSTM karena operasi konvolusi
                        dilakukan berulang di setiap timestep.''')
                
            st.warning('''Hasil dari kedua model tersebut adalah data yang sudah terkoreksi dengan data observasi referensinya.
                    Data hasil tersebut juga akan mengikuti resolusi dari data observai referensinya. Jadi, pemilihan data observasi referensi
                    menjadi sangat penting dalam menggunakan model ini. Selain data yang sudah terkoreksi, fitur lain dari samudra-ai ini adalah
                    melakukang slicing koordinat dan waktu, melakukan normalisasi data, otomatis menghasilkan grafik evaluasi model, grafik
                    Time Series perbandingan hasil model, dan Peta spasial perbandingan hasil model.''')
                
            st.divider()
            st.subheader('Evaluasi Hasil Model dengan Library Samudra-ai')

            col1,col2 = st.columns(2)
            with col1:

                # --- Grafik 1: Perbandingan Metrik Evaluasi Model ---
                @st.cache_data(show_spinner=False)
                def load_eval_data(filepath):
                    return pd.read_excel(filepath, sheet_name='eval')

                eval_file = "data/timeseries_comparison.xlsx"
                df_eval = load_eval_data(eval_file)

                # 'Melt' dataframe untuk mempermudah plotting dengan Plotly Express
                df_eval_melted = df_eval.melt(
                    id_vars='Source', 
                    value_vars=['RMSE', 'MAE', 'Bias'], 
                    var_name='Metrik', 
                    value_name='Nilai'
                )

                color_map = {
                    "GCM Asli": "lightcoral",  # Warna merah muda
                    "GCM Terkoreksi": "mediumseagreen" # Warna hijau medium
                }

                # Membuat grouped bar chart
                fig1 = px.bar(
                    df_eval_melted,
                    x="Metrik",
                    y="Nilai",
                    color="Source",
                    barmode="group",
                    color_discrete_map=color_map
                )

                fig1.update_layout(
                    # title="Evaluasi GCM sebelum vs sesudah menggunakan samudra-ai",
                    legend=dict(
                        orientation="h",  # 'h' untuk horizontal
                        yanchor="top",    # Jangkar di bagian atas legenda
                        y=0.9,           # Posisikan di bawah plot
                        xanchor="center", # Jangkar di tengah legenda
                        x=0.8             # Posisikan di tengah-tengah plot secara horizontal
                    )
                )
                
                st.plotly_chart(fig1, use_container_width=True)
                
            with col2:
                st.markdown(''' ''')
                st.markdown(''' ''')
                col3, col4 = st.columns(2)
                with col3:
                    st.metric(
                        label="Korelasi GCM Asli",
                        value=f"{df_eval.loc[0, 'Correlation']:.4f}"
                    )
                with col4:
                    st.metric(
                        label="Korelasi GCM Terkoreksi (samudra-ai)",
                        value=f"{df_eval.loc[1, 'Correlation']:.4f}",
                        delta=f"{(df_eval.loc[1, 'Correlation'] - df_eval.loc[0, 'Correlation']):.4f} (Peningkatan)"
                    )
                st.success("Nilai korelasi menunjukkan peningkatan yang signifikan antara data GCM asli dan GCM setelah menggunakan model CNN-LSTM pada **samudra-ai**")
                st.info("Grafik di samping membandingkan performa model GCM asli pada parameter tinggi muka laut bulanan dengan GCM yang telah dikoreksi menggunakan model CNN-LSTM pada **samudra-ai**. Metrik error yang lebih rendah (RMSE, MAE, Bias) dan korelasi yang lebih tinggi menunjukkan performa yang lebih baik.")

            # --- Grafik 2: Perbandingan Hasil Time Series ---
            @st.cache_data(show_spinner=False)
            def load_compare_data(filepath):
                df = pd.read_excel(filepath, sheet_name='compare')
                df['Time'] = pd.to_datetime(df['Time'])
                return df

            compare_file = "data/timeseries_comparison.xlsx"
            df_compare = load_compare_data(compare_file)

            # buat multi select
            line_options = df_compare.columns.drop('Time').tolist()

            # 2. Buat widget st.multiselect
            # Kita atur default untuk menampilkan data observasi dan hasil koreksi
            selected_lines = st.multiselect(
                "Pilih data untuk ditampilkan:",
                options=line_options,
                default=["Reanalysis (Obs)", "GCM Terkoreksi", "GCM Asli"]
            )

            fig2 = go.Figure()

            style_map = {
                    "Reanalysis (Obs)": {"color": "black", "width": 2},
                    "GCM Terkoreksi": {"color": "blue", "width": 2},
                    "GCM Asli": {"color": "red", "width": 2}
                }

            # 4. Loop melalui pilihan pengguna dan tambahkan garis ke grafik
            for line_name in selected_lines:
                fig2.add_trace(go.Scatter(
                    x=df_compare['Time'],
                    y=df_compare[line_name],
                    mode='lines',
                    name=line_name,
                    line=style_map.get(line_name), # Ambil gaya dari map
                    hovertemplate=(
                            f"<b>{line_name}</b><br>" + # Tampilkan nama garis dengan tebal
                            "Waktu: %{x|%d %B %Y}<br>" + # Format tanggal menjadi '01 September 1993'
                            "TML: %{y:.3f} m" + # Format nilai TML menjadi 3 angka desimal
                            "<extra></extra>" # Sembunyikan kotak info tambahan
                        )
                ))

            fig2.update_layout(
                title="Perbandingan Hasil Time Series Curah Hujan Bulanan",
                xaxis_title="Waktu",
                yaxis_title="mm/bulan",
                template="plotly_white",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
            )
            
            st.plotly_chart(fig2, use_container_width=True)
            
            col1,col2 = st.columns([0.8,0.2])
            with col1:
                st.markdown('''Grafik di atas menyajikan perbandingan antara data curah hujan bulanan dari reanalysis (observasi), GCM asli, 
                            GCM yang telah terkoreksi oleh model. Garis hitam yang mewakili data reanalysis (observasi)
                            menunjukkan fluktuasi curah hujan yang realistis dan menjadi referensi utama. Terlihat jelas bahwa data GCM asli
                            (garis merah) menunjukkan bias yang cukup signifikan, dengan nilai curah hujan yang umumnya lebih tinggi,
                            dan tidak merepresentasikan variabilitas yang diamati. Yang paling menarik adalah kinerja GCM yang telah terkoreksi
                            (garis biru), yang secara visual mempunyai pola temporal yang cukup baik dibandingkan nilai aslinya.
                            Hal ini menunjukkan bahwa model koreksi berhasil mengurangi bias dan menyelaraskan proyeksi GCM dengan nilai observasi
                            dunia nyata secara sangat efektif.''')
                
            with col2:
                st.success('''Pemanfaatan model ConvLSTM2D pada **samudra-ai** terbukti mampu meningkatkan akurasi data curah hujan dari model GCM.''')

            st.image('media/spatial_comparison_precip_model2.jpg', caption='Peta Perbandingan Pola Spasial hasil model ConvLSTM2D di Pulau Sulawesi')
            st.success('''Pada gambar di atas, dapat dilihat bahwa secara pola spasial dan peningkatan resolusi dari GCM asli,
                       sudah menyerupai dengan pola dan resolusi dari observasi referensinya. Model ConvLSTM2D pada **samudra-ai**
                       terbukti mampu menangani pola spasial yang kompleks dari data GCM.''')

            st.divider()

            st.subheader('Penggunaan Library Samudra-ai')

            st.markdown(''' ''')

            st.info('**1. Install Library**')
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("pip install samudra-ai")
            with col[1]:
                with st.container(border=True):
                    st.markdown("*`Lakukan pada code editor seperti Google Colab, VS Code, atau lainnya`*")

            st.info('**2. Import Library**')
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("""from samudra_ai import SamudraAI, SamudraAI2
from samudra_ai.data_loader import load_and_mask_dataset""")
                with col[1]:
                    with st.container(border=True):
                        st.markdown("*`SamudraAI adalah CNN-LSTM, SamudraAI2 adalah ConvLSTM2D`*")

            st.info('**3. Load dan Inisialisasi Data**')
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("hist = load_and_mask_dataset ('data_historical.nc', 'var_name_data_historical', ('latitude_min', 'latitude_max'), ('longitude_min', 'longitude_max'), ('periode awal (yyyy-mm-dd)', 'periode akhir (yyyy-mm-dd)'))")
                    st.code("obs = load_and_mask_dataset ('data_observasi.nc', 'var_name_data_observasi', ('latitude_min', 'latitude_max'), ('longitude_min', 'longitude_max'), ('periode awal (yyyy-mm-dd)', 'periode akhir (yyyy-mm-dd)'))")
                    st.code("proj = load_and_mask_dataset ('data_proyeksi.nc', 'var_name_data_proyeksi', ('latitude_min', 'latitude_max'), ('longitude_min', 'longitude_max'), ('periode awal (yyyy-mm-dd)', 'periode akhir (yyyy-mm-dd)'))")
            with col[1]:
                with st.container(border=True):
                    st.markdown("*`Data GCM dapat diunduh di ESGF`* (https://aims2.llnl.gov/search),\n\n*`Data Observasi dapat diunduh di Copernicus`* (https://www.copernicus.eu/en/access-data)\n\n*`load_and_mask_dataset untuk melakukan slicing koordinat dan waktu pada GCM.`*")

            st.info('**4. Training Model**')
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("model = SamudraAI(time_seq ='time_sequence')")
                    st.code("model.fit(hist, obs)")
                    st.code("model.plot_history(output_dir ='local_path/')")
            with col[1]:
                with st.container(border=True):
                    st.markdown("*`time_sequence adalah deret waktu bagi model untuk belajar, diisi nilai atau angka (misal 9 untuk bulanan, atau 60 untuk harian).`*\n\n*`local_path adalah nama direktori lokal pada perangkat.`*")

            st.info("**5. Simpan dan/atau Load Model**")
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("model.save('nama_model')")
                    st.code("model = SamudraAI.load('nama_model')")
            with col[1]:
                with st.container(border=True):
                    st.markdown("*`Proses save dan load model hasil training ini tidak wajib dilakukan. Langkah ini bisa diskip dan langsung ke langkah 6 dan langkah 7.`*")
                
            st.info("**6. Evaluasi dan Koreksi Data Baseline**")
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("""evaluation_df, corrected_hist = model.evaluate_and_plot (
                                raw_gcm_data = gcm, ref_data = obs, var_name_ref = 'sla',
                                output_dir = 'local_path/', mask_type = 'None',
                                save_corrected_path = 'nama_hist_terkoreksi.nc')`""")
            with col[1]:
                with st.container(border=True):
                    st.markdown("*`Sesuaikan nama variabel data, direktori lokal, dan nama file untuk penyimpanan`*\n\n*`Pilih jenis masking untuk pemetaan ('land' untuk daratan, 'ocean' untuk lautan, dan 'None' untuk tanpa masking).`*")

            st.info("**7. Koreksi Data Masa Depan**")
            col = st.columns(2)
            with col[0]:
                with st.container(border=True):
                    st.code("corrected_proj = model.correction (proj, save_path ='nama_proyeksi_terkoreksi.nc')")
            with col[1]:
                with st.container(border=True):
                    st.markdown("*`Sesuaikan nama file terkoreksi dan juga lokal direktori penyimpanannya`*")

            with st.expander(":blue-background[**Contoh Kode Lengkap**]"):
                with open("media/samudra-ai.txt", "r") as f:
                    file_contents = f.read()

                st.download_button(
                    label="⬇️ Unduh file",
                    data=file_contents,
                    file_name="samudra-ai.txt",
                    mime="text/plain")

            with st.sidebar:
                with st.expander(":blue-background[**Keterangan :**]"):
                    st.caption('''**Dokumentasi lebih lengkap dan detailnya terkait library samudra-ai, anda dapat kunjungi :**''')
                    st.caption('''https://pypi.org/project/samudra-ai/''')

            st.markdown(''' ''')
            st.success('''**Samudra-ai** dirancang untuk mendorong transfer teknologi dan penguatan kapasitas teknis dalam melakukan pengolahan data GCM
                        pada tingkat nasional hingga tingkat daerah untuk menyediakan informasi perubahan iklim yang terintegrasi.
                    **Samudra-ai** bertujuan tidak hanya sebagai alat bantu teknis, tetapi juga sebagai pionir dalam pemanfaatan AI untuk
                    sistem informasi perubahan iklim yang aplikatif, mendukung transparansi data, serta mempermudah akses terhadap informasi
                    yang terbuka, terstandar, dan berbasis bukti ilmiah.''')
        
        elif active_tool == 'GUI Anomali Suhu':
            col = st.columns((8,1), gap='small')
            with col[1]:
                st.write('')
                st.image('media/Logo_BMKG_(2010).png', width=50)
            with col[0]:
                st.title('GUI Analisis Anomali Suhu')

            st.divider()
            st.empty()
            st.markdown('''Selamat datang di GUI Analisis Anomali Suhu, sebuah tool  yang dirancang untuk mempermudah visualisasi dan analisis data anomali suhu udara di Indonesia.
                        Aplikasi ini sebagai salah satu solusi terintegrasi untuk mengolah, memperbarui, dan menyajikan informasi iklim secara cepat dan efisien.''')

            st.warning('''Aplikasi ini dibangun sepenuhnya menggunakan bahasa pemrograman Python, memanfaatkan kekuatan library open source seperti:''')
            col = st.columns((2,4))
            with col[0]:
                st.success('''Pandas & Numpy''')
            with col[1]:
                st.info('''Digunakan untuk manipulasi dan analisis data numerik yang efisien''')
            col = st.columns((2,4))
            with col[0]:
                st.success('''Matplotlib & Seaborn''')
            with col[1]:
                st.info('''Digunakan untuk menghasilkan grafik statis yang informatif''')
            col = st.columns((2,4))
            with col[0]:
                st.success('''Geopandas, Contextily, & Matplotlib-Scalebar''')
            with col[1]:
                st.info('''Digunakan untuk membuat visualisasi peta statis yang detail''')
            col = st.columns((2,4))
            with col[0]:
                st.success('''Folium & Plotly''')
            with col[1]:
                st.info('''Digunakan untuk menciptakan peta interaktif berbasis web (HTML) yang dinamis''')
            col = st.columns((2,4))
            with col[0]:
                st.success('''Tkinter''')
            with col[1]:
                st.info('''Digunakan untuk membangun antarmuka pengguna (GUI) yang intuitif dan ramah pengguna''')

            st.divider()

            st.warning('''Penggunaan aplikasi ini dirancang user friendly, adapaun langkah-langkah penggunaanya yaitu:''')
            
            st.markdown('''**1. Unduh & Jalankan App**''')
            st.info('''Silahkan klik tombol di bawah untuk mengunduh aplikasi GUI.exe. Lalu kemudian jalankan aplikasi dengan klik 2 kali.''')
            st.link_button(
                "⬇️ Download aplikasi",
                "https://drive.google.com/uc?export=download&id=1J36mymSCE5eFiVdUPTvC5E8urdykQTL5"
            )

            st.markdown('''**2. Pilih Sumber Data**''')
            st.info('''Tentukan file database harian utama  yang ingin Anda gunakan. Format excel yang digunakan seperti pada gambar di bawah.''')
            st.image("media/sc_excel.png", width=800)

            st.markdown('''**3. Update Database Harian**''')
            st.info('''Jika Anda memiliki data harian baru (misalnya dari bulan terakhir), pilih file tersebut dan klik tombol "Tambahkan..." untuk memperbarui database utama Anda secara otomatis.
                    Format file CSV yang digunakan adalah seperti di bawah ini:''')
            st.image("media/sc_harian.png", width=800)

            st.markdown('''**4. Jalankan Menu Analisis & Laporan**''')
            st.info('''Klik tombol Analisis Suhu Bulanan dan Analsis Suhu Tahunan untuk menghasilkan berbagai output (laporan teks, grafik, peta statis .png, dan rekap .xlsx) yang akan disimpan dalam folder baru.''')
            st.image("media/analisis_laporan.png", width=500)

            st.markdown('''**5. Lanjut ke Menu Peta Interaktif**''')
            st.info('''Beralih ke tab "Peta Interaktif ". Pilih file database utama yang sudah diperbarui, memilih tahun dan bulan, selanjutnya tentukan lokasi penyimpanan, lalu klik "Generate Peta Interaktif" untuk membuat file .html yang bisa dibuka di browser.''')
            st.image("media/peta_interaktif.png", width=500)

            st.markdown('''**6. Hasil laporan**''')
            st.info('''Semua hasil dari proses pada menu analisis dan laporan, semuanya akan otomatis tersimpan pada folder dimana GUI.exe tersimpan.''')
            st.image("media/sc_hasil.png", width=800)

            st.markdown('''**7. Hasil peta HTML**''')
            st.info('''Hasil dari proses pada menu peta interaktif berbentuk file .html interaktif yang dapat dimuat di browser.''')
            show_html = st.checkbox("🗺️ Buka & Tampilkan Peta Interaktif HTML (File: ~53 MB)", value=False, key="show_folium_html")
            if show_html:
                html_path = "data/html.html"
                if os.path.exists(html_path):
                    with open(html_path, "r", encoding="utf-8") as f:
                        html_data = f.read()
                    st.components.v1.html(html_data, height=600, scrolling=True)
                else:
                    st.warning("File `data/html.html` tidak ditemukan.")

            st.markdown(''' ''')
            st.success('''**GUI Analisis Anomali Suhu** memberikan berbagai keuntungan seperti **Efisiensi Waktu**, **Konsistensi Data**,
                       **Visualisasi Komprehensif**, **Fleksibilitas**, dan **Kemudahan Penggunaan**. Dengan tool ini,
                       analisis data anomali suhu menjadi lebih cepat, akurat, dan mudah diakses.''')

    def display_Glosarium():
        # Menginisialisasi list kosong untuk menyimpan tag dan responses
        tags = []
        responses = []

        # Menelusuri data JSON dan menambahkan ke list
        for intent in data['intents']:
            tag = intent['tag']
            response_list = intent['responses']
            for response in response_list:
                tags.append(tag)
                responses.append(response)

        # Membuat DataFrame dari list tags dan responses
        df = pd.DataFrame({'Istilah': tags, 'Penjelasan': responses})

        # Menghapus index dari DataFrame
        df_reset = df.reset_index(drop=True)

        # Menambahkan kolom index baru yang dimulai dari 1
        df_reset.index = df_reset.index + 1

        # Menampilkan tabel di Streamlit
        st.header("Tabel Istilah Perubahan Iklim")
        st.markdown('Berdasarkan Dokumen Annex I: Glossary dari IPCC Tahun 2019')

        # Menampilkan tabel interaktif tervirtualisasi (jauh lebih ringan dari st.table)
        st.dataframe(df_reset, use_container_width=True, height=600)

    # option menu pada sidebar
    with st.sidebar:
        selected_option = option_menu("Utilitas", ["Tools", "Glosarium"], 
            icons=['tools', 'table'], 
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
    if selected_option == "Tools":
        display_Tools()
    elif selected_option == "Glosarium":
        display_Glosarium()

    # form logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')
else:
    st.stop()
