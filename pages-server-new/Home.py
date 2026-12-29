import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from st_pages import show_pages, Page
from auth import authenticate
from datetime import datetime, timedelta
import os
import openpyxl

# Set layout
st.set_page_config(
        page_title="Dashboard Perubahan Iklim",
        page_icon="🏠",
        layout="wide",
        initial_sidebar_state="expanded"
    )

# Fungsi untuk mencatat log user login sekali per sesi
def log_user_access(name):
    if not st.session_state.get("logged_flag", False):
        log_dir = "logs"
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, "user_access.log")
        with open(log_file, "a") as f:
            f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {name} accessed the dashboard\n")
        st.session_state["logged_flag"] = True

# Fungsi untuk mencatat logout/session expired
def log_logout(name):
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "user_access.log")
    with open(log_file, "a") as f:
        f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {name} logged out or session expired\n")

# Fungsi untuk memeriksa expiry time
def check_expiry():
    if 'login_time' in st.session_state and 'expiry_minutes' in st.session_state:
        expiry_duration = timedelta(minutes=st.session_state['expiry_minutes'])
        current_time = datetime.now()
        if current_time - st.session_state['login_time'] > expiry_duration:
            name = st.session_state.get("name", "Unknown")
            log_logout(name)
            st.session_state['authentication_status'] = False
            st.session_state['logged_flag'] = False  # reset flag log
            st.rerun()

# Membaca file CSS
if os.path.exists("data/style.css"):
    with open("data/style.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
elif os.path.exists("data/style_new.css"):
    with open("data/style_new.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# logo
st.logo('media/logo-new-ok.png') # logo pada sidebar menu

# Menampilkan logo di atas form login
with st.container():
    col1, col2, col3 = st.columns([5, 2, 5])  # Tengahkan dengan kolom
    with col2:
        st.image("media/Logo_Dashboard.png", width=200)
        # st.markdown("<h2 style='text-align: center;'>Selamat Datang di Dashboard</h2>", unsafe_allow_html=True)

# form login
authenticator, name = authenticate()

if authenticator:
    check_expiry()  # Cek expiry time
    log_user_access(name)
    st.write(f'Halo *{name}*, Selamat Datang') # Nama akun setelah login
    logout_placeholder = st.sidebar.empty()  # posisi logout di sidebar paling bawah
    # membuat 2 kolom
    col = st.columns((1,8), gap='small')
    with col[0]:
        st.write('')
        st.image('media/Logo_BMKG_(2010).png', width=70)
    with col[1]:
        st.title('Dashboard Perubahan Iklim Indonesia')

    st.divider()

    # Lokasi file excel
    file_path = "data/anomali_suhu_multimodel_2025_new.xlsx"

    def _file_mtime(path):
        try:
            return os.path.getmtime(path) if os.path.exists(path) else 0
        except Exception:
            return 0

    @st.cache_data
    def load_multimodel_data(path, mtime=0):
        return pd.read_excel(path)

    if "home_multimodel_df" not in st.session_state or st.session_state.get("home_multimodel_mtime") != _file_mtime(file_path):
        st.session_state["home_multimodel_df"] = load_multimodel_data(file_path, mtime=_file_mtime(file_path))
        st.session_state["home_multimodel_mtime"] = _file_mtime(file_path)

    df = st.session_state["home_multimodel_df"]

    # st.markdown('''<h1 style="font-size:24px;">Tes kalimat dengan ukuran teks lebih besar.</h1>''', unsafe_allow_html=True)

    st.markdown('''Pemanasan global telah menjadi salah satu isu lingkungan yang paling mendesak di abad ke-21. 
        Fenomena ini merujuk pada peningkatan suhu rata-rata permukaan bumi akibat peningkatan konsentrasi gas rumah kaca di atmosfer. 
        Sejak era Revolusi Industri, kegiatan manusia, seperti pembakaran bahan bakar fosil, deforestasi, 
        dan peningkatan aktivitas industri, telah menghasilkan emisi karbon dioksida (CO2), metana, 
        dan gas lainnya yang berperan besar dalam perubahan iklim.''')

    st.markdown('''Secara global, data menunjukkan bahwa dekade terakhir merupakan periode terpanas yang pernah tercatat. 
        Organisasi Meteorologi Dunia (WMO) melaporkan bahwa suhu global rata-rata telah meningkat lebih dari 1,3°C 
        sejak era pra-industri, dan tren ini terus berlanjut. Peningkatan suhu ini menyebabkan perubahan drastis 
        pada sistem cuaca global, termasuk peningkatan frekuensi gelombang panas, pengurangan es di kutub, 
        dan kenaikan permukaan laut.''')

    # membaca file excel untuk beberapa sheet
    models = sorted(df['Model'].unique())
    selected_models = st.multiselect(
        "Pilih model suhu:",
        models,
        default=models
    )

    df = df[df['Model'].isin(selected_models)]

    # df = get_excel_data(file_path, sheet_name='Global', session_key="global_indo")
    
    MODEL_COLORS = {
        "GISTEMP": "#1f77b4",       
        "HadCRUT": "#d62728",    
        "NOAAGlobalTemp": "#2ca02c",      
        "Berkeley Earth": "#daa520"    
    }

    # Membuat line chart gabungan untuk kolom 'Suhu' dan 'Normal'
    fig_series = px.line(
        df,
        x='Tahun',
        y='Anomaly',
        color='Model',
        line_dash='Region',
        color_discrete_map=MODEL_COLORS,
        custom_data=['Model', 'Region'],
        line_dash_map={
            'Global': 'solid',
            'Indonesia': 'dot'
        },
        labels={
            'Anomaly': 'Anomali Suhu (°C)',
            'Tahun': 'Tahun',
            'Model': '',
            'Region': ''
        },
        width=2000,
        height=500
    )

    # Menambahkan poin dan label ke grafik untuk kolom 'Suhu'
    # Global → lebih tebal
    fig_series.update_traces(
        selector=lambda t: t.line.dash == 'solid',
        line=dict(width=2)
    )

    # Indonesia → lebih tipis
    fig_series.update_traces(
        selector=lambda t: t.line.dash == 'dot',
        line=dict(width=1.2),
        opacity=0.8
    )

    # Menambahkan poin dan label ke grafik untuk kolom 'Normal'
    fig_series.update_traces(
        hovertemplate=
            '<b>Tahun</b>: %{x}<br>' +
            '<b>Anomali</b>: %{y:.2f} °C<br>' +
            '<b>Model</b>: %{customdata[0]}<br>' +
            '<b>Region</b>: %{customdata[1]}<br>' +
            '<extra></extra>'
    )

    for trace in fig_series.data:
        model = trace.customdata[0][0]
        region = trace.customdata[0][1]

        # Nama legend eksplisit
        trace.name = f"{region} – {model}"

        # Legend per kombinasi
        trace.legendgroup = f"{region}_{model}"

        # Pastikan semua muncul
        trace.showlegend = True

    # update layout chart terkait judul dan legend
    fig_series.update_layout(
        title={
            'text': "Anomali Suhu Global dan Indonesia Periode 1850–2025",
            'x': 0.5,
            'y': 0.95,
            'xanchor': 'center',
            'yanchor': 'top',
            'font': {'size': 22}
        },
        legend=dict(
            orientation='v',
            yanchor='top',
            y=0.97,
            xanchor='left',
            x=0,
            # bgcolor='rgba(240,240,240,0.9)',
            bordercolor='lightgrey',
            borderwidth=0.5,
            font=dict(size=9)
        ),
        yaxis=dict(
            tickfont=dict(size=14),
            titlefont=dict(size=16),
            zeroline=True,
            zerolinewidth=0.5,
            zerolinecolor='lightgrey'
        ),
        xaxis=dict(
            tickfont=dict(size=14),
            titlefont=dict(size=16)
        )
    )

    # Menampilkan grafik gabungan suhu dan anomali
    st.plotly_chart(fig_series, use_container_width=True)
    # st.caption('**Sumber Data :** Multi Model (NOAA, GIS, HADCRUT)')

    st.divider()

    col1, col2 = st.columns([0.75,0.25])

    with col1:
        st.info('''Pengamatan iklim di Indonesia dimulai pertama kali pada tahun 1866 di Jakarta. Kenaikan suhu di Indonesia 
            terus meningkat sejak masa pra-industri seiring dengan perubahan iklim global. Laju dan nilai kenaikan suhu 
            permukaan di Indonesia relatif lebih rendah dibandingkan kenaikan suhu global. Gletser di dekat Puncak 
            Jaya, Papua, Indonesia, yang merupakan gletser tropis terakhir di wilayah Pasifik Barat, baru-baru ini lapisan 
            es mengalami penurunan yang cukup pesat dan laju penipisannya meningkat sebesar 5,4 kali lipat, ditambah 
            dengan peningkatan tajam pada episode El Nino tahun 2015-2016 (**Permana dkk, 2019**).''')
    with col2:
        st.warning('''Kondisi iklim Indonesia pada tahun **2025** mengalami tahun **terpanas ke-6 sepanjang sejarah** sebesar +0,38°C 
            dibandingkan suhu normal tahun 1991-2020.''')

    # Load the Excel data secara lazy per-sheet (bukan 131 sheet sekaligus)
    file_path2 = "data/suhu-harian-awal-2026.xlsx"

    @st.cache_data
    def get_excel_sheet_names(path, mtime=0):
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        names = list(wb.sheetnames)
        wb.close()
        return names

    @st.cache_data
    def load_single_excel_sheet(path, sheet_name, mtime=0):
        return pd.read_excel(path, sheet_name=sheet_name)

    _fp2_mtime = _file_mtime(file_path2)
    sheet_names = get_excel_sheet_names(file_path2, mtime=_fp2_mtime)

    col1,col2,col3 = st.columns(3)
    with col1:
        selected_sheet = st.selectbox("Pilih wilayah:", sheet_names)

    # Simpan pilihan sheet ke session_state
    st.session_state["selected_sheet"] = selected_sheet

    # Cache per sheet di session_state agar klik berikutnya 0 ms
    _sheet_cache_key = f"home_sheet_{selected_sheet}_{_fp2_mtime}"
    if _sheet_cache_key not in st.session_state:
        st.session_state[_sheet_cache_key] = load_single_excel_sheet(file_path2, selected_sheet, mtime=_fp2_mtime)

    df_selected = st.session_state[_sheet_cache_key]

    with col2:
        min_range = st.number_input("Batas Minimum Axis (°C):", value=24, step=1)
    with col3:
        max_range = st.number_input("Batas Maximum Axis (°C):", value=29, step=1)

    # Ambil data dari sheet terpilih
    df1 = df_selected

    # Deteksi kolom tahun secara otomatis (kolom yang merupakan angka)
    year_cols = [c for c in df1.columns if str(c).strip().isdigit()]
    latest_year = max([int(c) for c in year_cols]) if year_cols else 2025
    record_year = 2024  # Tahun terpanas rekor sepanjang sejarah pengamatan BMKG

    # Convert DataFrame from wide to long format (Periode is the identifier, others are years)
    df_melt = df1[['Periode'] + year_cols]
    df_long = df_melt.melt(id_vars=['Periode'], var_name='Year', value_name='Temperature')
    df_long['Year'] = df_long['Year'].astype(int)

    # Label kategori tahun
    record_label = f"{record_year} (Rekor Terpanas)"
    latest_label = f"{latest_year} (Tahun Terbaru)" if latest_year != record_year else f"{record_year} (Rekor Terpanas)"

    # Create a new column to map each year into the defined ranges
    def map_year_to_range(year):
        if year == record_year:
            return record_label
        elif year == latest_year and latest_year != record_year:
            return latest_label
        elif 1981 <= year <= 1990:
            return '1981-1990'
        elif 1991 <= year <= 2000:
            return '1991-2000'
        elif 2001 <= year <= 2010:
            return '2001-2010'
        elif 2011 <= year <= 2020:
            return '2011-2020'
        elif 2021 <= year < latest_year and year != record_year:
            return '2021-2023'
        return 'Other'

    df_long['YearRange'] = df_long['Year'].apply(map_year_to_range)

    # Urutan kategori agar garis historis dirender terlebih dahulu, lalu 2025 dan 2024 paling atas
    category_order = ['1981-1990', '1991-2000', '2001-2010', '2011-2020', '2021-2023']
    if latest_year != record_year:
        category_order.append(latest_label)
    category_order.append(record_label)

    # Define the color map for the year ranges
    color_map = {
        '1981-1990': '#5d98bc',
        '1991-2000': '#8ab1c5',
        '2001-2010': '#e4d3c6',
        '2011-2020': '#e0af97',
        '2021-2023': '#ce775c',
    }
    if latest_year != record_year:
        color_map[latest_label] = '#fc8d59'   # Merah-oranye ramping (tahun berjalan)
    color_map[record_label] = '#d73027'       # Merah tegas tebal (rekor terpanas)

    # Create the line plot using Plotly Express
    fig = px.line(df_long, x='Periode', y='Temperature', color='YearRange',
                color_discrete_map=color_map, line_group='Year',
                category_orders={'YearRange': category_order})

    # Remove the default legend to avoid duplicates
    fig.update_traces(showlegend=False)

    # Add custom traces to the legend (manually add them using invisible scatter plots)
    for category in category_order:
        if category in color_map:
            color = color_map[category]
            l_width = 2.0 if category == record_label else (1.5 if category == latest_label else 1.5)
            fig.add_scatter(x=[None], y=[None], mode='lines', line=dict(color=color, width=l_width), name=category)

    # Update each trace for opacity, width, and custom hovertemplate
    for trace in fig.data:
        t_name = str(trace.name)
        if record_label in t_name or t_name == str(record_year):
            trace.opacity = 1.0
            trace.line.width = 3.5  # Garis tebal merah paling depan
        elif latest_label in t_name or t_name == str(latest_year):
            trace.opacity = 0.95
            trace.line.width = 2.0  # Garis merah agak tipis tahun terupdate
        elif any(c in t_name for c in ['Persentil', 'Median']):
            pass
        else:
            trace.opacity = 0.25
            trace.line.width = 1.2  # Garis historis tipis transparan

        # Customize the hovertemplate for each year line
        trace.hovertemplate = (
            "<b>Tahun: %{customdata}</b><br>"
            "Suhu: %{y:.2f} °C<br>"
            "Tanggal/Bulan: %{x}<br>"
            "<extra></extra>"
        )
        if trace.y is not None:
            trace.customdata = [t_name] * len(trace.y)

    # Add percentile lines using the percentiles DataFrame
    percentiles_names = ['Persentil 5', 'Median', 'Persentil 95']

    percentile_styles = {
        'Persentil 5': {'color': 'darkblue', 'line_dash': 'dot'},
        'Median': {'color': 'black', 'line_dash': 'solid'},
        'Persentil 95': {'color': 'darkgreen', 'line_dash': 'dot'}
    }

    # Add percentile lines with full opacity after the year lines
    for percentile in percentiles_names:
        if percentile in df1.columns:
            fig.add_scatter(
                x=df1['Periode'], 
                y=df1[percentile], 
                mode='lines', 
                line=dict(color=percentile_styles[percentile]['color'], 
                        dash=percentile_styles[percentile]['line_dash'], 
                        width=2),
                name=percentile,
                opacity=1,
                hovertemplate=(
                    f"<b>{percentile}</b><br>"
                    "Suhu: %{y:.2f} °C<br>"
                    "Tanggal/Bulan: %{x}<br>"
                    "<extra></extra>"
                )
            )

    # Update layout to adjust size and make the plot clearer
    fig.update_layout(
        title={'text': f"Suhu Udara Rata-Rata Harian {selected_sheet} Tahun 1981-{latest_year}", 'x': 0.5, 'y': 0.95,
            'xanchor': 'center', 'yanchor': 'top', 'font': {'size': 22}},
        showlegend=True,
        margin={'t':70},
        height=500,  # ukuran chart
        legend=dict(title='Keterangan', y=0.6),
        xaxis=dict(
            title="Bulan",
            tickfont=dict(size=14),
            titlefont=dict(size=16),
            tickmode='array',
            tickvals=[15, 45, 72, 105, 135, 165, 195, 225, 255, 285, 315, 345],
            ticktext=['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'],
        ),
        yaxis=dict(
            title="Derajat Celcius (°C)",
            tickfont=dict(size=14),
            titlefont=dict(size=16),
            range=[min_range, max_range],
            dtick=1
        )
    )

    # Tambahkan garis vertikal di tengah setiap bulan
    bulan_positions = [15, 45, 75, 105, 135, 165, 195, 225, 255, 285, 315, 345]

    for pos in bulan_positions:
        fig.add_vline(
            x=pos,
            line=dict(color="gray", width=1, dash="solid"),
            opacity=0.3
        )

    # Display the chart in Streamlit
    st.plotly_chart(fig, use_container_width=True)

    st.caption('**Sumber Data :** Stasiun Observasi BMKG')

    # membuat narasi dalam keterangan
    with st.expander(":blue-background[Keterangan :]"):
        st.caption(f'''
                    **Suhu Udara Tahun {record_year} (Rekor Terpanas) :**
                    *Garis tebal warna Merah.*''')
        if latest_year != record_year:
            st.caption(f'''
                        **Suhu Udara Tahun {latest_year} (Tahun Berjalan) :**
                        *Garis warna Merah-Oranye (lebih tipis).*''')
        st.caption(('''
                    **Suhu Udara Tahun 1981-2023 :**
                    *Garis tipis warna Biru Muda - Terracotta.*'''))
        
    st.markdown(f'''Grafik di atas merupakan grafik suhu udara harian Indonesia selama setahun dari rata-rata nilai suhu udara 
             hasil observasi di seluruh Stasiun BMKG dari periode 1981 s.d {latest_year}. Garis berwarna biru muda hingga terracotta merupakan periode historis tahun 1981 s.d 2023, 
             garis merah tebal adalah tahun **{record_year}** sebagai **rekor tahun terpanas**, dan garis merah-oranye adalah data pemantauan tahun berjalan **{latest_year}**.
             Secara umum tahun 2024 memecahkan rekor terpanas sepanjang sejarah pengamatan BMKG dengan anomali mencapai **+0.8 °C** di atas normal 1991-2020.''')
    st.markdown(f'''Untuk melihat grafik suhu harian periode 1981-{latest_year} pada **masing-masing stasiun BMKG di Indonesia**, silahkan pilih menu dropdown di atas.''')
       
    # daftar halaman / menu
    show_pages(
        [
            Page("pages/Home.py", "Home", "🏠"),
            Page("pages/Indikator.py", "Indikator Perubahan Iklim", "📈"),
            Page("pages/Proyeksi.py", "Proyeksi Perubahan Iklim", "🗺"),
            Page("pages/Dekadal.py", "Prediksi Dekadal", "🌏"),
            Page("pages/Survei.py", "Survei Perubahan Iklim", "📝"),
            Page("pages/Arsip.py", "Arsip dan Dokumentasi", "📁"),
            Page("pages/Tabel.py", "Utilitas", "⚙️"),
        ]
    )

    # form logout
    with logout_placeholder:
        authenticator.logout('Logout', 'sidebar')
        # Saat logout manual, reset log flag agar bisa login ulang dan log lagi
        st.session_state['logged_flag'] = False
else:
    st.stop()