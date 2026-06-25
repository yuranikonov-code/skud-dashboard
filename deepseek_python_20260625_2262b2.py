import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, time
import plotly.express as px
import plotly.graph_objects as go

# ============================================================
# 1. НАСТРОЙКА СТРАНИЦЫ
# ============================================================

st.set_page_config(
    page_title="СКУД Дашборд",
    page_icon="🚪",
    layout="wide"
)

st.markdown("""
<style>
    .main-header { font-size: 2.5rem; font-weight: 700; color: #1a1a2e; margin-bottom: 1rem; }
    .sub-header { font-size: 1.2rem; color: #4a4a6a; margin-bottom: 2rem; }
    .metric-card { background-color: #f8f9fa; border-radius: 10px; padding: 1rem; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center; }
    .metric-value { font-size: 2rem; font-weight: 700; color: #1a1a2e; }
    .metric-label { font-size: 0.9rem; color: #6c757d; }
    .good { color: #28a745; }
    .warning { color: #ffc107; }
    .danger { color: #dc3545; }
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-header">🚪 СКУД Дашборд</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Анализ соблюдения трудовой дисциплины на основе данных СКУД</div>', unsafe_allow_html=True)

# ============================================================
# 2. КОНФИГУРАЦИЯ
# ============================================================

CONFIG = {
    'start_day': time(7, 50),
    'end_day': time(17, 0),
    'grace_time': time(8, 5),
    'main_points': ['Турникет центральный (1)', 'Турникет центральный (2)'],
    'grace_points': ['Центральная вход (3)', 'Центральная калитка (4)'],
    'weekdays': [0, 1, 2, 3, 4],
}

# ============================================================
# 3. ФУНКЦИИ ОБРАБОТКИ
# ============================================================

def load_and_preprocess(df):
    df.columns = ['Дата', 'Время', 'Точка_доступа', 'Направление', 
                  'Событие', 'Пусто1', 'Пусто2', 'Служебный', 'ФИО']
    df = df[df['Событие'] == 'Зарегистрирован проход.'].copy()
    df['Дата_время'] = pd.to_datetime(df['Дата'] + ' ' + df['Время'])
    df['Дата'] = pd.to_datetime(df['Дата'])
    df['Время'] = pd.to_datetime(df['Время'], format='%H:%M:%S').dt.time
    df['ФИО'] = df['ФИО'].str.strip()
    df['День_недели'] = df['Дата'].dt.day_name(locale='ru_RU')
    df['Месяц'] = df['Дата'].dt.month_name(locale='ru_RU')
    return df

def analyze_employee(employee_df, config, period_start, period_end):
    mask = (employee_df['Дата'] >= period_start) & (employee_df['Дата'] <= period_end)
    mask &= employee_df['Дата'].dt.weekday.isin(config['weekdays'])
    days_data = employee_df[mask]
    days = days_data['Дата'].unique()
    
    total_days = len(days)
    late_days = []
    early_departures = []
    only_arrival = []
    only_departure = []
    no_turnstile = []
    weekday_stats = {'Monday': 0, 'Tuesday': 0, 'Wednesday': 0, 'Thursday': 0, 'Friday': 0}
    daily_status = {}
    
    for day in days:
        day_data = employee_df[employee_df['Дата'] == day]
        turnstile_data = day_data[day_data['Точка_доступа'].isin(config['main_points'])]
        grace_data = day_data[day_data['Точка_доступа'].isin(config['grace_points'])]
        
        arrival = turnstile_data[turnstile_data['Направление'] == 'выход']
        departure = turnstile_data[turnstile_data['Направление'] == 'вход']
        
        has_late = False
        has_early = False
        
        if not arrival.empty:
            first_arrival = arrival.iloc[0]['Время']
            if first_arrival > config['start_day']:
                late_days.append((day, first_arrival))
                has_late = True
                weekday_stats[day.strftime('%A')] = weekday_stats.get(day.strftime('%A'), 0) + 1
        else:
            grace_morning = grace_data[grace_data['Время'] <= config['grace_time']]
            if grace_morning.empty:
                no_turnstile.append(day)
        
        if not departure.empty:
            last_departure = departure.iloc[-1]['Время']
            if last_departure < config['end_day']:
                early_departures.append((day, last_departure))
                has_early = True
        else:
            only_arrival.append(day)
        
        if not arrival.empty and departure.empty:
            only_arrival.append(day)
        elif arrival.empty and not departure.empty:
            only_departure.append(day)
        elif arrival.empty and departure.empty:
            no_turnstile.append(day)
        
        if has_late or has_early:
            daily_status[day] = '⚠️'
        elif day in no_turnstile:
            daily_status[day] = '❌'
        else:
            daily_status[day] = '✅'
    
    return {
        'total_days': total_days,
        'late_days': late_days,
        'early_departures': early_departures,
        'only_arrival': only_arrival,
        'only_departure': only_departure,
        'no_turnstile': no_turnstile,
        'weekday_stats': weekday_stats,
        'daily_status': daily_status,
    }

def calculate_score(stats):
    total_issues = (len(stats['late_days']) + len(stats['early_departures']) + 
                    len(stats['only_arrival']) + len(stats['only_departure']) + len(stats['no_turnstile']))
    if total_issues == 0:
        return 2, "Нет нарушений"
    elif total_issues <= 2:
        return 1, "Единичные нарушения"
    else:
        return 0, "Систематические нарушения"

def process_data(df, period_start, period_end, config):
    all_results = {}
    for employee in df['ФИО'].unique():
        emp_data = df[df['ФИО'] == employee]
        all_results[employee] = analyze_employee(emp_data, config, period_start, period_end)
    
    report = []
    for employee, stats in all_results.items():
        score, score_desc = calculate_score(stats)
        report.append({
            'ФИО': employee,
            'Общее кол-во дней': stats['total_days'],
            'Опоздания (шт)': len(stats['late_days']),
            'Дни без опозданий': stats['total_days'] - len(stats['late_days']),
            'Даты и время опозданий': ', '.join([f"{d.strftime('%d.%m.%Y')} ({t.strftime('%H:%M:%S')})" for d, t in stats['late_days']]),
            'Ранние уходы (дата/время)': ', '.join([f"{d.strftime('%d.%m.%Y')} ({t.strftime('%H:%M:%S')})" for d, t in stats['early_departures']]),
            'Только приход (даты)': ', '.join([d.strftime('%d.%m.%Y') for d in stats['only_arrival']]),
            'Только уход (даты)': ', '.join([d.strftime('%d.%m.%Y') for d in stats['only_departure']]),
            'Полное отсутствие проходов (даты)': ', '.join([d.strftime('%d.%m.%Y') for d in stats['no_turnstile']]),
            'Баллы': score,
            'Оценка': score_desc,
        })
    return pd.DataFrame(report), all_results

# ============================================================
# 4. ИНТЕРФЕЙС
# ============================================================

# ---- Боковая панель ----
with st.sidebar:
    st.header("📂 Загрузка данных")
    
    uploaded_file = st.file_uploader(
        "Загрузите выгрузку из СКУД (Excel)",
        type=["xlsx", "xls"]
    )
    
    st.markdown("---")
    st.header("⚙️ Параметры")
    
    col1, col2 = st.columns(2)
    with col1:
        period_start = st.date_input("Начало", datetime(2026, 3, 1), format="DD.MM.YYYY")
    with col2:
        period_end = st.date_input("Конец", datetime(2026, 5, 31), format="DD.MM.YYYY")
    
    st.markdown("---")
    st.header("🎯 Фильтры")
    
    score_filter = st.multiselect("Баллы", options=[2, 1, 0], default=[2, 1, 0])
    late_filter = st.selectbox("Опоздания", options=["Все", "Только с опозданиями", "Только без опозданий"])
    search_name = st.text_input("🔍 Поиск по ФИО")

# ---- Основная область ----
if uploaded_file is not None:
    with st.spinner("🔄 Загрузка данных..."):
        df = pd.read_excel(uploaded_file, header=10)
        df = load_and_preprocess(df)
        
        period_start_dt = datetime.combine(period_start, datetime.min.time())
        period_end_dt = datetime.combine(period_end, datetime.max.time())
        
        report_df, all_results = process_data(df, period_start_dt, period_end_dt, CONFIG)
        
        filtered_df = report_df[report_df['Баллы'].isin(score_filter)]
        if late_filter == "Только с опозданиями":
            filtered_df = filtered_df[filtered_df['Опоздания (шт)'] > 0]
        elif late_filter == "Только без опозданий":
            filtered_df = filtered_df[filtered_df['Опоздания (шт)'] == 0]
        if search_name:
            filtered_df = filtered_df[filtered_df['ФИО'].str.contains(search_name, case=False, na=False)]
    
    # ---- KPI ----
    if not filtered_df.empty:
        col1, col2, col3, col4, col5 = st.columns(5)
        
        with col1:
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-value">{len(filtered_df)}</div>
                <div class="metric-label">👥 Сотрудников</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            avg_score = filtered_df['Баллы'].mean()
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-value">{avg_score:.2f}</div>
                <div class="metric-label">⭐ Средний балл</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            total_late = filtered_df['Опоздания (шт)'].sum()
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-value warning">{total_late}</div>
                <div class="metric-label">⏰ Опозданий</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            score_2 = len(filtered_df[filtered_df['Баллы'] == 2])
            pct = score_2 / len(filtered_df) * 100
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-value good">{score_2} ({pct:.0f}%)</div>
                <div class="metric-label">✅ Без нарушений</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col5:
            score_0 = len(filtered_df[filtered_df['Баллы'] == 0])
            pct = score_0 / len(filtered_df) * 100
            st.markdown(f"""
            <div class="metric-card">
                <div class="metric-value danger">{score_0} ({pct:.0f}%)</div>
                <div class="metric-label">❌ Системные нарушения</div>
            </div>
            """, unsafe_allow_html=True)
    
    st.markdown("---")
    
    # ---- Диаграммы ----
    if not filtered_df.empty:
        tab1, tab2, tab3 = st.tabs(["📊 Аналитика", "📋 Рейтинг", "👤 Сотрудник"])
        
        with tab1:
            col1, col2 = st.columns(2)
            
            with col1:
                st.subheader("Распределение баллов")
                score_counts = filtered_df['Баллы'].value_counts().sort_index()
                fig = px.bar(
                    x=score_counts.index, y=score_counts.values,
                    color=score_counts.index,
                    color_discrete_map={2: '#28a745', 1: '#ffc107', 0: '#dc3545'},
                    labels={'x': 'Баллы', 'y': 'Количество сотрудников'},
                    text=score_counts.values
                )
                fig.update_traces(textposition='outside')
                fig.update_layout(showlegend=False, height=400)
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                st.subheader("Опоздания по дням недели")
                weekday_map = {'Monday': 'ПН', 'Tuesday': 'ВТ', 'Wednesday': 'СР', 'Thursday': 'ЧТ', 'Friday': 'ПТ'}
                weekday_counts = {'ПН': 0, 'ВТ': 0, 'СР': 0, 'ЧТ': 0, 'ПТ': 0}
                for emp, stats in all_results.items():
                    for eng_day, count in stats['weekday_stats'].items():
                        ru_day = weekday_map.get(eng_day, eng_day[:2])
                        if ru_day in weekday_counts:
                            weekday_counts[ru_day] += count
                
                fig = px.bar(
                    x=list(weekday_counts.keys()), y=list(weekday_counts.values()),
                    color=list(weekday_counts.values()),
                    color_continuous_scale=['#28a745', '#ffc107', '#dc3545'],
                    labels={'x': 'День недели', 'y': 'Количество опозданий'},
                    text=list(weekday_counts.values())
                )
                fig.update_traces(textposition='outside')
                fig.update_layout(showlegend=False, height=400)
                st.plotly_chart(fig, use_container_width=True)
        
        with tab2:
            st.subheader("📋 Рейтинг сотрудников")
            display_cols = ['ФИО', 'Общее кол-во дней', 'Опоздания (шт)', 'Баллы', 'Оценка']
            display_df = filtered_df[display_cols].copy()
            display_df = display_df.sort_values(['Баллы', 'Опоздания (шт)'], ascending=[False, True])
            st.dataframe(display_df, use_container_width=True, height=400)
            
            csv = display_df.to_csv(index=False).encode('utf-8-sig')
            st.download_button("📥 Скачать CSV", csv, "скуд_рейтинг.csv", "text/csv")
        
        with tab3:
            st.subheader("👤 Детальный отчет по сотруднику")
            employee_list = sorted(filtered_df['ФИО'].unique())
            selected_employee = st.selectbox("Выберите сотрудника", employee_list)
            
            if selected_employee:
                emp_data = filtered_df[filtered_df['ФИО'] == selected_employee].iloc[0]
                st.markdown(f"**ФИО:** {emp_data['ФИО']}")
                st.markdown(f"**Баллы:** {emp_data['Баллы']} ({emp_data['Оценка']})")
                st.markdown(f"**Рабочих дней:** {emp_data['Общее кол-во дней']}")
                st.markdown(f"**Опозданий:** {emp_data['Опоздания (шт)']}")
                
                if pd.notna(emp_data['Даты и время опозданий']) and emp_data['Даты и время опозданий']:
                    st.markdown(f"**Опоздания:** {emp_data['Даты и время опозданий']}")
                if pd.notna(emp_data['Ранние уходы (дата/время)']) and emp_data['Ранние уходы (дата/время)']:
                    st.markdown(f"**Ранние уходы:** {emp_data['Ранние уходы (дата/время)']}")

else:
    st.info("👆 Загрузите файл выгрузки из СКУД в левой панели")

st.markdown("---")
st.caption(f"📊 СКУД Дашборд | {datetime.now().strftime('%d.%m.%Y %H:%M')}")