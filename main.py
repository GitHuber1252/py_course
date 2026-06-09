import tkinter as tk
import os
import sys
from tkinter import ttk, filedialog, messagebox
import json
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import linprog

# Импорт классов поездов
from trains.Numberseries import Numberseries
from trains.Rusich import Rusich
from trains.Oka import Oka
from trains.Moskva import Moskva
from trains.Moskva_2020 import Moskva_2020

# Импорт классов эскалаторов
from escalators.EscalatorBase import EscalatorBase
from escalators.EscalatorN import N_series
from escalators.EscalatorEM import EM_series
from escalators.EscalatorLT import LT_series
from escalators.EscalatorET import ET_series
from escalators.EscalatorE import E_series
from escalators.EscalatorModern import Modern_series

from PassengerForecast import PassengerForecast

# Импорт классов билетных автоматов
from ticket_vending.TicketVendingBase import TicketVendingMachine
from ticket_vending.BAM2 import BAM2
from ticket_vending.BAM3 import BAM3
from ticket_vending.NewTerminal import NewGenerationTVM
from ticket_vending.InfoTerminal import InformationTerminal



def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS  # PyInstaller temp folder
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

def unify_to_numberseries_characteristics(train):
    default = {
        "Максимальная скорость (км/ч)": 85,
        "Сидячие места (шт)": 40,
        "Энергопотребление (кВт·ч/км)": 20,
        "Уровень шума (дБ)": 75,
        "Срок службы (лет)": 30
    }
    unified = {}
    for key in default:
        unified[key] = train.characteristics.get(key, default[key])
    return unified

def normalize_relative_to_base(chars, base_chars, inverse_keys):
    normalized = {}
    for key in chars:
        value = chars[key]
        base_val = base_chars[key]
        if base_val == 0:
            normalized[key] = 1.0
        else:
            if key in inverse_keys:
                normalized[key] = base_val / value if value != 0 else 1.0
            else:
                normalized[key] = value / base_val
    return normalized

def create_radial_relative(data, base_chars, inverse_keys, title="Сравнение характеристик"):
    if not data:
        print("Нет данных для радиальной диаграммы.")
        return

    char_names = list(base_chars.keys())
    angles = np.linspace(0, 2 * np.pi, len(char_names), endpoint=False).tolist()
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(projection="polar"))

    for name, chars in data:
        rel = normalize_relative_to_base(chars, base_chars, inverse_keys)
        values = [rel[char] for char in char_names]
        values += values[:1]
        ax.plot(angles, values, 'o-', linewidth=2, label=name)

    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(char_names, fontsize=10)
    ax.set_ylim(0, max([max(normalize_relative_to_base(chars, base_chars, inverse_keys).values())
                         for _, chars in data]) + 0.1)
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.0))
    ax.set_title(title, pad=20)
    plt.tight_layout()
    plt.show()

def create_bar_chart_relative(objects, base_obj, title="Сравнение технического уровня"):
    base_level = base_obj.technical_level
    names = [f"{obj.name}\n({obj.__class__.__name__})" for obj in objects]
    rel_levels = [obj.technical_level / base_level for obj in objects]

    sorted_pairs = sorted(zip(rel_levels, names), reverse=True)
    rel_levels, names = zip(*sorted_pairs)

    plt.figure(figsize=(10, 6))
    bars = plt.bar(names, rel_levels, color='skyblue')
    for bar, val in zip(bars, rel_levels):
        plt.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02,
                 f"{val:.2f}", ha='center', va='bottom')
    plt.xlabel("Образец")
    plt.ylabel("Относительный технический уровень (база = 1)")
    plt.title(title)
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    plt.show()

# ========== Унификация для эскалаторов ==========
def unify_to_escalatorbase_characteristics(escalator):
    default = {
        "Максимальная высота подъема (м)": 30,
        "Скорость движения (м/с)": 0.75,
        "Пропускная способность (чел/час)": 8000,
        "Энергопотребление (кВт·ч)": 15,
        "Уровень шума (дБ)": 70,
        "Срок службы (лет)": 40
    }
    unified = {}
    for key in default:
        unified[key] = escalator.characteristics.get(key, default[key])
    return unified

# ========== Унификация для билетных автоматов ==========
def unify_to_tvm_characteristics(machine, exclude_binary=False):
    default = {
        "Скорость транзакции (сек)": 15,
        "Количество поддерживаемых типов билетов": 8,
        "Наличие приёма наличных (0/1)": 1,
        "Наличие бесконтактной оплаты (0/1)": 1,
        "Наличие биометрии (0/1)": 0,
        "Наличие видеосвязи с оператором (0/1)": 0,
        "Энергопотребление (кВт·ч)": 0.3,
        "Срок службы (лет)": 10
    }
    binary_keys = ["Наличие приёма наличных (0/1)", "Наличие бесконтактной оплаты (0/1)",
                   "Наличие биометрии (0/1)", "Наличие видеосвязи с оператором (0/1)"]
    unified = {}
    for key in default:
        if exclude_binary and key in binary_keys:
            continue
        unified[key] = machine.characteristics.get(key, default[key])
    return unified

# ========== Инициализация предустановленных данных ==========
def create_default_trains():
    base_train = Numberseries.from_dict({
        'name': '81-717.5М/714.5М (базовый)',
        'characteristics': {
            "Максимальная скорость (км/ч)": 85,
            "Сидячие места (шт)": 40,
            "Энергопотребление (кВт·ч/км)": 20,
            "Уровень шума (дБ)": 80,
            "Срок службы (лет)": 30
        }
    })
    base_train.calculate_technical_level()

    train_rusich = Rusich.from_dict({
        'name': '81-740.4/741.4 «Русич»',
        'characteristics': {
            "Максимальная скорость (км/ч)": 90,
            "Сидячие места (шт)": 46,
            "Ширина дверного проёма (мм)": 1400,
            "Наличие кондиционирования (0/1)": 1,
            "Уровень шума (дБ)": 72
        }
    })

    train_oka = Oka.from_dict({
        'name': '81-760А/761А/763А «Ока»',
        'characteristics': {
            "Максимальная скорость (км/ч)": 95,
            "Сидячие места (шт)": 40,
            "Наличие сквозного прохода (0/1)": 1,
            "Энергопотребление (кВт·ч/км)": 22,
            "Уровень шума (дБ)": 75
        }
    })

    train_moskva = Moskva.from_dict({
        'name': '81-765.4/766.4/767.4 «Москва-2019»',
        'characteristics': {
            "Максимальная скорость (км/ч)": 95,
            "Сидячие места (шт)": 38,
            "Ширина дверного проёма (мм)": 1600,
            "Наличие USB-зарядок (0/1)": 1,
            "Уровень шума (дБ)": 68
        }
    })

    train_moskva2020 = Moskva_2020.from_dict({
        'name': '81-775/776/777 «Москва-2020»',
        'characteristics': {
            "Максимальная скорость (км/ч)": 100,
            "Сидячие места (шт)": 36,
            "Ширина межвагонного перехода (мм)": 1600,
            "Наличие USB-зарядок (0/1)": 1,
            "Уровень шума (дБ)": 65
        }
    })

    all_trains = [base_train, train_rusich, train_oka, train_moskva, train_moskva2020]
    for t in all_trains:
        t.calculate_technical_level()
    return base_train, all_trains

def create_default_escalators():
    base_esc = N_series.from_dict({
        'name': 'Эскалатор серии Н',
        'characteristics': {
            "Максимальная высота подъема (м)": 40,
            "Скорость движения (м/с)": 0.75,
            "Пропускная способность (чел/час)": 8000,
            "Энергопотребление (кВт·ч)": 20,
            "Уровень шума (дБ)": 75,
            "Срок службы (лет)": 30
        }
    })
    base_esc.calculate_technical_level()

    esc_em = EM_series.from_dict({
        'name': 'Эскалатор серии ЭМ',
        'characteristics': {
            "Максимальная высота подъема (м)": 53.5,
            "Скорость движения (м/с)": 0.8,
            "Пропускная способность (чел/час)": 8500,
            "Энергопотребление (кВт·ч)": 18,
            "Уровень шума (дБ)": 72,
            "Срок службы (лет)": 35
        }
    })

    esc_lt = LT_series.from_dict({
        'name': 'Эскалатор серии ЛТ',
        'characteristics': {
            "Максимальная высота подъема (м)": 50,
            "Скорость движения (м/с)": 0.9,
            "Пропускная способность (чел/час)": 9000,
            "Энергопотребление (кВт·ч)": 16,
            "Уровень шума (дБ)": 70,
            "Срок службы (лет)": 40
        }
    })

    esc_et = ET_series.from_dict({
        'name': 'Эскалатор серии ЭТ',
        'characteristics': {
            "Максимальная высота подъема (м)": 65,
            "Скорость движения (м/с)": 0.95,
            "Пропускная способность (чел/час)": 9500,
            "Энергопотребление (кВт·ч)": 15,
            "Уровень шума (дБ)": 68,
            "Срок службы (лет)": 45
        }
    })

    esc_e = E_series.from_dict({
        'name': 'Эскалатор серии Е',
        'characteristics': {
            "Максимальная высота подъема (м)": 75,
            "Скорость движения (м/с)": 1.0,
            "Пропускная способность (чел/час)": 10000,
            "Энергопотребление (кВт·ч)": 14,
            "Уровень шума (дБ)": 65,
            "Срок службы (лет)": 50
        }
    })

    esc_modern = Modern_series.from_dict({
        'name': 'Современные серии эскалаторов (ТК-65, FT-935 и др.)',
        'characteristics': {
            "Максимальная высота подъема (м)": 100,
            "Скорость движения (м/с)": 1.0,
            "Пропускная способность (чел/час)": 12000,
            "Энергопотребление (кВт·ч)": 12,
            "Уровень шума (дБ)": 62,
            "Срок службы (лет)": 50
        }
    })

    all_escalators = [base_esc, esc_em, esc_lt, esc_et, esc_e, esc_modern]
    for e in all_escalators:
        e.calculate_technical_level()
    return base_esc, all_escalators

def create_default_tvm():
    base_tvm = BAM2.from_dict({
        'name': 'БАМ-2',
        'characteristics': {
            "Скорость транзакции (сек)": 25,
            "Количество поддерживаемых типов билетов": 3,
            "Наличие приёма наличных (0/1)": 1,
            "Наличие бесконтактной оплаты (0/1)": 0,
            "Наличие биометрии (0/1)": 0,
            "Наличие видеосвязи с оператором (0/1)": 0,
            "Энергопотребление (кВт·ч)": 0.4,
            "Срок службы (лет)": 10
        }
    })
    base_tvm.calculate_technical_level()

    tvm_bam3 = BAM3.from_dict({
        'name': 'БАМ-3',
        'characteristics': {
            "Скорость транзакции (сек)": 18,
            "Количество поддерживаемых типов билетов": 12,
            "Наличие приёма наличных (0/1)": 1,
            "Наличие бесконтактной оплаты (0/1)": 1,
            "Наличие биометрии (0/1)": 0,
            "Наличие видеосвязи с оператором (0/1)": 0,
            "Энергопотребление (кВт·ч)": 0.35,
            "Срок службы (лет)": 10
        }
    })

    tvm_newgen = NewGenerationTVM.from_dict({
        'name': 'Инновационный автомат (новое поколение)',
        'characteristics': {
            "Скорость транзакции (сек)": 10,
            "Количество поддерживаемых типов билетов": 15,
            "Наличие приёма наличных (0/1)": 0,
            "Наличие бесконтактной оплаты (0/1)": 1,
            "Наличие биометрии (0/1)": 1,
            "Наличие видеосвязи с оператором (0/1)": 1,
            "Энергопотребление (кВт·ч)": 0.25,
            "Срок службы (лет)": 12
        }
    })

    tvm_infoterm = InformationTerminal.from_dict({
        'name': 'Информационный терминал',
        'characteristics': {
            "Скорость транзакции (сек)": 15,
            "Количество поддерживаемых типов билетов": 10,
            "Наличие приёма наличных (0/1)": 0,
            "Наличие бесконтактной оплаты (0/1)": 1,
            "Наличие биометрии (0/1)": 0,
            "Наличие видеосвязи с оператором (0/1)": 0,
            "Энергопотребление (кВт·ч)": 0.3,
            "Срок службы (лет)": 10
        }
    })

    all_tvm = [base_tvm, tvm_bam3, tvm_newgen, tvm_infoterm]
    for m in all_tvm:
        m.calculate_technical_level()
    return base_tvm, all_tvm

# ========== Класс приложения ==========
class TransportComparisonApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Компонент информационно-аналитической системы «Метрополитен»")
        self.root.geometry("800x600")

        # Данные поездов
        self.base_train, self.default_trains = create_default_trains()
        self.user_trains = []

        # Данные эскалаторов
        self.base_esc, self.default_escalators = create_default_escalators()
        self.user_escalators = []

        # Данные билетных автоматов
        self.base_tvm, self.default_tvm = create_default_tvm()
        self.user_tvm = []

        # Прогноз 
        self.forecast_model = PassengerForecast('Metro.csv')
        self.degree_var = tk.IntVar(value=2)     

        self.train_manual_entries = {}
        self.escalator_manual_entries = {}
        self.tvm_manual_entries = {}  

        self.create_widgets()

    def create_widgets(self):
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=10, pady=10)

        # ===== Вкладка "Транспортные средства" =====
        self.transport_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.transport_frame, text="Технический уровень")

        # Верхняя панель выбора типа
        self.type_var = tk.StringVar(value="trains")
        radio_frame = ttk.Frame(self.transport_frame)
        radio_frame.pack(fill='x', padx=10, pady=5)
        ttk.Radiobutton(radio_frame, text="Поезда", variable=self.type_var, value="trains",
                        command=self.on_type_selected).pack(side='left', padx=5)
        ttk.Radiobutton(radio_frame, text="Эскалаторы", variable=self.type_var, value="escalators",
                        command=self.on_type_selected).pack(side='left', padx=5)
        ttk.Radiobutton(radio_frame, text="Билетные автоматы", variable=self.type_var, value="tvm",
                        command=self.on_type_selected).pack(side='left', padx=5)

        # Контейнер для панелей каждого типа
        self.content_frame = ttk.Frame(self.transport_frame)
        self.content_frame.pack(fill='both', expand=True, padx=10, pady=10)

        # Создаём три отдельных панели (каждая содержит внутренний Notebook с  вкладками)
        self.trains_panel = self.create_trains_panel(self.content_frame)
        self.escalators_panel = self.create_escalators_panel(self.content_frame)
        self.tvm_panel = self.create_tvm_panel(self.content_frame)

        # Показываем панель поездов по умолчанию, остальные скрываем
        self.trains_panel.pack(fill='both', expand=True)
        self.escalators_panel.pack_forget()
        self.tvm_panel.pack_forget()

        self.frame_forecast = ttk.Frame(self.notebook)
        self.notebook.add(self.frame_forecast, text="Прогноз")
        self.setup_forecast_tab()

        self.frame_optimization = ttk.Frame(self.notebook)
        self.notebook.add(self.frame_optimization, text="Оптимизация")
        self.setup_optimization_tab()

    def create_trains_panel(self, parent):
        """Создаёт панель для поездов: внутренний Notebook с вкладками 'Предустановленные' и 'Загрузить JSON'."""
        panel = ttk.Frame(parent)
        notebook = ttk.Notebook(panel)
        notebook.pack(fill='both', expand=True)

        # ---- Вкладка "Предустановленные" ----
        frame_default = ttk.Frame(notebook)
        notebook.add(frame_default, text="Предустановленные")
        # Таблица
        columns = ('name', 'level')
        self.tree_trains_default = ttk.Treeview(frame_default, columns=columns, show='headings', height=8)
        self.tree_trains_default.heading('name', text='Название поезда')
        self.tree_trains_default.heading('level', text='Технический уровень')
        self.tree_trains_default.column('name', width=400)
        self.tree_trains_default.column('level', width=150, anchor='center')
        self.tree_trains_default.pack(pady=10, padx=10, fill='both', expand=True)
        self.update_trains_default_table()
        btn_plot = ttk.Button(frame_default, text="Построить диаграммы",
                              command=self.plot_trains_default_diagrams)
        btn_plot.pack(pady=10)

        # ---- Вкладка "Загрузить JSON" ----
        frame_user = ttk.Frame(notebook)
        notebook.add(frame_user, text="Загрузить JSON")
        lbl_info = ttk.Label(frame_user,
                             text="Загрузите JSON-файл с данными поездов.\n"
                                  "Формат: список объектов с полями 'name' и 'characteristics'.\n"
                                  "Характеристики: Максимальная скорость (км/ч), Сидячие места (шт),\n"
                                  "Энергопотребление (кВт·ч/км), Уровень шума (дБ), Срок службы (лет).")
        lbl_info.pack(pady=10)
        btn_load = ttk.Button(frame_user, text="Загрузить JSON", command=self.load_trains_json)
        btn_load.pack(pady=5)
        # Таблица загруженных
        self.tree_trains_user = ttk.Treeview(frame_user, columns=columns, show='headings', height=6)
        self.tree_trains_user.heading('name', text='Название поезда')
        self.tree_trains_user.heading('level', text='Технический уровень')
        self.tree_trains_user.column('name', width=400)
        self.tree_trains_user.column('level', width=150, anchor='center')
        self.tree_trains_user.pack(pady=10, padx=10, fill='both', expand=True)
        self.btn_plot_trains_user = ttk.Button(frame_user, text="Построить диаграммы по загруженным данным",
                                               command=self.plot_trains_user_diagrams, state='disabled')
        self.btn_plot_trains_user.pack(pady=10)

         # ---- 3. Добавить вручную (новая вкладка) ----
        frame_manual = ttk.Frame(notebook)
        notebook.add(frame_manual, text="Добавить вручную")

        # Поля ввода характеристик
        labels = [
            "Название:", "Максимальная скорость (км/ч):", "Сидячие места (шт):",
            "Энергопотребление (кВт·ч/км):", "Уровень шума (дБ):", "Срок службы (лет):"
        ]
        defaults = ["Новый поезд", "85", "40", "20", "75", "30"]
        row = 0
        for i, (label, default) in enumerate(zip(labels, defaults)):
            ttk.Label(frame_manual, text=label).grid(row=row, column=0, padx=5, pady=5, sticky='e')
            entry = ttk.Entry(frame_manual)
            entry.insert(0, default)
            entry.grid(row=row, column=1, padx=5, pady=5, sticky='w')
            self.train_manual_entries[label] = entry
            row += 1

        btn_add = ttk.Button(frame_manual, text="Добавить поезд", command=self.add_train_manual)
        btn_add.grid(row=row, column=0, columnspan=2, pady=10)

        return panel

    def add_train_manual(self):
        """Создаёт поезд из введённых вручную данных и добавляет в список user_trains."""
        try:
            name = self.train_manual_entries["Название:"].get().strip()
            if not name:
                raise ValueError("Название не может быть пустым")
            characteristics = {
                "Максимальная скорость (км/ч)": float(self.train_manual_entries["Максимальная скорость (км/ч):"].get()),
                "Сидячие места (шт)": int(self.train_manual_entries["Сидячие места (шт):"].get()),
                "Энергопотребление (кВт·ч/км)": float(self.train_manual_entries["Энергопотребление (кВт·ч/км):"].get()),
                "Уровень шума (дБ)": float(self.train_manual_entries["Уровень шума (дБ):"].get()),
                "Срок службы (лет)": int(self.train_manual_entries["Срок службы (лет):"].get())
            }
            train = Numberseries.from_dict({'name': name, 'characteristics': characteristics})
            train.calculate_technical_level()
            self.user_trains.append(train)
            self.update_trains_user_table()
            self.btn_plot_trains_user.config(state='normal')
            messagebox.showinfo("Успех", f"Поезд '{name}' добавлен.")
        except Exception as e:
            messagebox.showerror("Ошибка ввода", f"Неверные данные:\n{e}")

    def update_trains_user_table(self):
        """Обновляет таблицу пользовательских поездов."""
        for item in self.tree_trains_user.get_children():
            self.tree_trains_user.delete(item)
        for train in self.user_trains:
            self.tree_trains_user.insert('', 'end', values=(train.name, f"{train.technical_level:.4f}"))

    def create_escalators_panel(self, parent):
        """Создаёт панель для эскалаторов."""
        panel = ttk.Frame(parent)
        notebook = ttk.Notebook(panel)
        notebook.pack(fill='both', expand=True)

        # Предустановленные
        frame_default = ttk.Frame(notebook)
        notebook.add(frame_default, text="Предустановленные")
        columns = ('name', 'level')
        self.tree_escalators = ttk.Treeview(frame_default, columns=columns, show='headings', height=8)
        self.tree_escalators.heading('name', text='Название эскалатора')
        self.tree_escalators.heading('level', text='Технический уровень')
        self.tree_escalators.column('name', width=400)
        self.tree_escalators.column('level', width=150, anchor='center')
        self.tree_escalators.pack(pady=10, padx=10, fill='both', expand=True)
        self.update_escalators_table()
        btn_plot = ttk.Button(frame_default, text="Построить диаграммы",
                              command=self.plot_escalators_diagrams)
        btn_plot.pack(pady=10)

        # Загрузить JSON
        frame_user = ttk.Frame(notebook)
        notebook.add(frame_user, text="Загрузить JSON")
        lbl_info = ttk.Label(frame_user,
                             text="Загрузите JSON-файл с данными эскалаторов.\n"
                                  "Формат: список объектов с полями 'name' и 'characteristics'.\n"
                                  "Характеристики: Максимальная высота подъема (м), Скорость движения (м/с),\n"
                                  "Пропускная способность (чел/час), Энергопотребление (кВт·ч),\n"
                                  "Уровень шума (дБ), Срок службы (лет).")
        lbl_info.pack(pady=10)
        btn_load = ttk.Button(frame_user, text="Загрузить JSON", command=self.load_escalators_json)
        btn_load.pack(pady=5)
        self.tree_escalators_user = ttk.Treeview(frame_user, columns=columns, show='headings', height=6)
        self.tree_escalators_user.heading('name', text='Название эскалатора')
        self.tree_escalators_user.heading('level', text='Технический уровень')
        self.tree_escalators_user.column('name', width=400)
        self.tree_escalators_user.column('level', width=150, anchor='center')
        self.tree_escalators_user.pack(pady=10, padx=10, fill='both', expand=True)
        self.btn_plot_escalators_user = ttk.Button(frame_user, text="Построить диаграммы по загруженным данным",
                                                   command=self.plot_escalators_user_diagrams, state='disabled')
        self.btn_plot_escalators_user.pack(pady=10)
        frame_manual = ttk.Frame(notebook)
        notebook.add(frame_manual, text="Добавить вручную")

        labels = [
            "Название:", "Максимальная высота подъема (м):", "Скорость движения (м/с):",
            "Пропускная способность (чел/час):", "Энергопотребление (кВт·ч):",
            "Уровень шума (дБ):", "Срок службы (лет):"
        ]
        defaults = ["Новый эскалатор", "30", "0.75", "8000", "15", "70", "40"]
        row = 0
        for i, (label, default) in enumerate(zip(labels, defaults)):
            ttk.Label(frame_manual, text=label).grid(row=row, column=0, padx=5, pady=5, sticky='e')
            entry = ttk.Entry(frame_manual)
            entry.insert(0, default)
            entry.grid(row=row, column=1, padx=5, pady=5, sticky='w')
            self.escalator_manual_entries[label] = entry
            row += 1

        btn_add = ttk.Button(frame_manual, text="Добавить эскалатор", command=self.add_escalator_manual)
        btn_add.grid(row=row, column=0, columnspan=2, pady=10)

        return panel

    def add_escalator_manual(self):
        try:
            name = self.escalator_manual_entries["Название:"].get().strip()
            if not name:
                raise ValueError("Название не может быть пустым")
            characteristics = {
                "Максимальная высота подъема (м)": float(self.escalator_manual_entries["Максимальная высота подъема (м):"].get()),
                "Скорость движения (м/с)": float(self.escalator_manual_entries["Скорость движения (м/с):"].get()),
                "Пропускная способность (чел/час)": int(self.escalator_manual_entries["Пропускная способность (чел/час):"].get()),
                "Энергопотребление (кВт·ч)": float(self.escalator_manual_entries["Энергопотребление (кВт·ч):"].get()),
                "Уровень шума (дБ)": float(self.escalator_manual_entries["Уровень шума (дБ):"].get()),
                "Срок службы (лет)": int(self.escalator_manual_entries["Срок службы (лет):"].get())
            }
            esc = EscalatorBase.from_dict({'name': name, 'characteristics': characteristics})
            esc.calculate_technical_level()
            self.user_escalators.append(esc)
            self.update_escalators_user_table()
            self.btn_plot_escalators_user.config(state='normal')
            messagebox.showinfo("Успех", f"Эскалатор '{name}' добавлен.")
        except Exception as e:
            messagebox.showerror("Ошибка ввода", f"Неверные данные:\n{e}")

    def update_escalators_user_table(self):
        for item in self.tree_escalators_user.get_children():
            self.tree_escalators_user.delete(item)
        for esc in self.user_escalators:
            self.tree_escalators_user.insert('', 'end', values=(esc.name, f"{esc.technical_level:.4f}"))

    def create_tvm_panel(self, parent):
        """Создаёт панель для билетных автоматов."""
        panel = ttk.Frame(parent)
        notebook = ttk.Notebook(panel)
        notebook.pack(fill='both', expand=True)

        # Предустановленные
        frame_default = ttk.Frame(notebook)
        notebook.add(frame_default, text="Предустановленные")
        columns = ('name', 'level')
        self.tree_tvm = ttk.Treeview(frame_default, columns=columns, show='headings', height=8)
        self.tree_tvm.heading('name', text='Название автомата')
        self.tree_tvm.heading('level', text='Технический уровень')
        self.tree_tvm.column('name', width=400)
        self.tree_tvm.column('level', width=150, anchor='center')
        self.tree_tvm.pack(pady=10, padx=10, fill='both', expand=True)
        self.update_tvm_table()
        btn_plot = ttk.Button(frame_default, text="Построить диаграммы",
                              command=self.plot_tvm_diagrams)
        btn_plot.pack(pady=10)

        # Загрузить JSON
        frame_user = ttk.Frame(notebook)
        notebook.add(frame_user, text="Загрузить JSON")
        lbl_info = ttk.Label(frame_user,
                             text="Загрузите JSON-файл с данными билетных автоматов.\n"
                                  "Формат: список объектов с полями 'name' и 'characteristics'.\n"
                                  "Характеристики: Скорость транзакции (сек), Количество поддерживаемых типов билетов,\n"
                                  "Наличие приёма наличных (0/1), Наличие бесконтактной оплаты (0/1),\n"
                                  "Наличие биометрии (0/1), Наличие видеосвязи с оператором (0/1),\n"
                                  "Энергопотребление (кВт·ч), Срок службы (лет).")
        lbl_info.pack(pady=10)
        btn_load = ttk.Button(frame_user, text="Загрузить JSON", command=self.load_tvm_json)
        btn_load.pack(pady=5)
        self.tree_tvm_user = ttk.Treeview(frame_user, columns=columns, show='headings', height=6)
        self.tree_tvm_user.heading('name', text='Название автомата')
        self.tree_tvm_user.heading('level', text='Технический уровень')
        self.tree_tvm_user.column('name', width=400)
        self.tree_tvm_user.column('level', width=150, anchor='center')
        self.tree_tvm_user.pack(pady=10, padx=10, fill='both', expand=True)
        self.btn_plot_tvm_user = ttk.Button(frame_user, text="Построить диаграммы по загруженным данным",
                                            command=self.plot_tvm_user_diagrams, state='disabled')
        self.btn_plot_tvm_user.pack(pady=10)
        frame_manual = ttk.Frame(notebook)
        notebook.add(frame_manual, text="Добавить вручную")

        labels = [
            "Название:", "Скорость транзакции (сек):", "Количество поддерживаемых типов билетов:",
            "Наличие приёма наличных (0/1):", "Наличие бесконтактной оплаты (0/1):",
            "Наличие биометрии (0/1):", "Наличие видеосвязи с оператором (0/1):",
            "Энергопотребление (кВт·ч):", "Срок службы (лет):"
        ]
        defaults = ["Новый автомат", "15", "8", "1", "1", "0", "0", "0.3", "10"]
        row = 0
        for i, (label, default) in enumerate(zip(labels, defaults)):
            ttk.Label(frame_manual, text=label).grid(row=row, column=0, padx=5, pady=5, sticky='e')
            entry = ttk.Entry(frame_manual)
            entry.insert(0, default)
            entry.grid(row=row, column=1, padx=5, pady=5, sticky='w')
            self.tvm_manual_entries[label] = entry
            row += 1

        btn_add = ttk.Button(frame_manual, text="Добавить автомат", command=self.add_tvm_manual)
        btn_add.grid(row=row, column=0, columnspan=2, pady=10)

        return panel

    def add_tvm_manual(self):
        try:
            name = self.tvm_manual_entries["Название:"].get().strip()
            if not name:
                raise ValueError("Название не может быть пустым")
            characteristics = {
                "Скорость транзакции (сек)": float(self.tvm_manual_entries["Скорость транзакции (сек):"].get()),
                "Количество поддерживаемых типов билетов": int(self.tvm_manual_entries["Количество поддерживаемых типов билетов:"].get()),
                "Наличие приёма наличных (0/1)": int(self.tvm_manual_entries["Наличие приёма наличных (0/1):"].get()),
                "Наличие бесконтактной оплаты (0/1)": int(self.tvm_manual_entries["Наличие бесконтактной оплаты (0/1):"].get()),
                "Наличие биометрии (0/1)": int(self.tvm_manual_entries["Наличие биометрии (0/1):"].get()),
                "Наличие видеосвязи с оператором (0/1)": int(self.tvm_manual_entries["Наличие видеосвязи с оператором (0/1):"].get()),
                "Энергопотребление (кВт·ч)": float(self.tvm_manual_entries["Энергопотребление (кВт·ч):"].get()),
                "Срок службы (лет)": int(self.tvm_manual_entries["Срок службы (лет):"].get())
            }
            tvm = TicketVendingMachine.from_dict({'name': name, 'characteristics': characteristics})
            tvm.calculate_technical_level()
            self.user_tvm.append(tvm)
            self.update_tvm_user_table()
            self.btn_plot_tvm_user.config(state='normal')
            messagebox.showinfo("Успех", f"Автомат '{name}' добавлен.")
        except Exception as e:
            messagebox.showerror("Ошибка ввода", f"Неверные данные:\n{e}")

    def update_tvm_user_table(self):
        for item in self.tree_tvm_user.get_children():
            self.tree_tvm_user.delete(item)
        for tvm in self.user_tvm:
            self.tree_tvm_user.insert('', 'end', values=(tvm.name, f"{tvm.technical_level:.4f}"))

    def on_type_selected(self):
        """Переключает видимость панелей в зависимости от выбранного типа."""
        self.trains_panel.pack_forget()
        self.escalators_panel.pack_forget()
        self.tvm_panel.pack_forget()
        if self.type_var.get() == "trains":
            self.trains_panel.pack(fill='both', expand=True)
        elif self.type_var.get() == "escalators":
            self.escalators_panel.pack(fill='both', expand=True)
        else:
            self.tvm_panel.pack(fill='both', expand=True)

    # ------------------- Методы обновления таблиц (остались без изменений) -------------------
    def update_trains_default_table(self):
        for item in self.tree_trains_default.get_children():
            self.tree_trains_default.delete(item)
        for train in self.default_trains:
            self.tree_trains_default.insert('', 'end', values=(train.name, f"{train.technical_level:.4f}"))

    def update_escalators_table(self):
        for item in self.tree_escalators.get_children():
            self.tree_escalators.delete(item)
        for esc in self.default_escalators:
            self.tree_escalators.insert('', 'end', values=(esc.name, f"{esc.technical_level:.4f}"))

    def update_tvm_table(self):
        for item in self.tree_tvm.get_children():
            self.tree_tvm.delete(item)
        for tvm in self.default_tvm:
            self.tree_tvm.insert('', 'end', values=(tvm.name, f"{tvm.technical_level:.4f}"))

    # ------------------- Методы построения диаграмм (без изменений) -------------------
    def plot_trains_default_diagrams(self):
        create_bar_chart_relative(self.default_trains, self.base_train,
                                  title="Сравнение технического уровня поездов (база = Numberseries)")
        base_unified = unify_to_numberseries_characteristics(self.base_train)
        unified_data = [(t.name, unify_to_numberseries_characteristics(t)) for t in self.default_trains]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Уровень шума (дБ)", "Энергопотребление (кВт·ч/км)"],
                               title="Сравнение характеристик поездов (относительно базового)")

    def plot_escalators_diagrams(self):
        create_bar_chart_relative(self.default_escalators, self.base_esc,
                                  title="Сравнение технического уровня эскалаторов (база = серия Н)")
        base_unified = unify_to_escalatorbase_characteristics(self.base_esc)
        unified_data = [(e.name, unify_to_escalatorbase_characteristics(e)) for e in self.default_escalators]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Энергопотребление (кВт·ч)", "Уровень шума (дБ)"],
                               title="Сравнение характеристик эскалаторов (относительно базового)")

    def plot_tvm_diagrams(self):
        create_bar_chart_relative(self.default_tvm, self.base_tvm,
                                  title="Сравнение технического уровня билетных автоматов (база = БАМ-2)")
        base_unified = unify_to_tvm_characteristics(self.base_tvm, exclude_binary=True)
        unified_data = [(m.name, unify_to_tvm_characteristics(m, exclude_binary=True)) for m in self.default_tvm]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Скорость транзакции (сек)", "Энергопотребление (кВт·ч)"],
                               title="Сравнение характеристик билетных автоматов (без учёта бинарных признаков)")


    def load_trains_json(self):
        filepath = filedialog.askopenfilename(
            title="Выберите JSON-файл",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not filepath:
            return
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать файл:\n{e}")
            return
        if not isinstance(data, list):
            messagebox.showerror("Ошибка", "JSON должен содержать список объектов.")
            return
        self.user_trains.clear()
        for item in self.tree_trains_user.get_children():
            self.tree_trains_user.delete(item)
        for idx, item in enumerate(data):
            if not isinstance(item, dict) or 'name' not in item or 'characteristics' not in item:
                messagebox.showwarning("Предупреждение",
                                       f"Элемент {idx} пропущен: отсутствуют 'name' или 'characteristics'.")
                continue
            try:
                train = Numberseries.from_dict(item)
                train.calculate_technical_level()
                self.user_trains.append(train)
                self.tree_trains_user.insert('', 'end', values=(train.name, f"{train.technical_level:.4f}"))
            except Exception as e:
                messagebox.showwarning("Предупреждение",
                                       f"Не удалось создать поезд из элемента {idx}:\n{e}")
        if self.user_trains:
            self.btn_plot_trains_user.config(state='normal')
            messagebox.showinfo("Готово", f"Загружено поездов: {len(self.user_trains)}")
        else:
            self.btn_plot_trains_user.config(state='disabled')
            messagebox.showwarning("Внимание", "Не удалось загрузить ни одного поезда.")

    def plot_trains_user_diagrams(self):
        if not self.user_trains:
            messagebox.showwarning("Нет данных", "Сначала загрузите корректный JSON-файл.")
            return
        all_for_bar = [self.base_train] + self.user_trains
        create_bar_chart_relative(all_for_bar, self.base_train,
                                  title="Сравнение технического уровня (пользовательские поезда)")
        base_unified = unify_to_numberseries_characteristics(self.base_train)
        unified_data = [(t.name, unify_to_numberseries_characteristics(t)) for t in self.user_trains]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Уровень шума (дБ)", "Энергопотребление (кВт·ч/км)"],
                               title="Сравнение характеристик загруженных поездов (база = Numberseries)")

    # ------------------- Вкладка эскалаторов (предустановленные) -------------------
    def setup_escalators_tab(self):
        columns = ('name', 'level')
        self.tree_escalators = ttk.Treeview(self.frame_escalators, columns=columns, show='headings', height=8)
        self.tree_escalators.heading('name', text='Название эскалатора')
        self.tree_escalators.heading('level', text='Технический уровень')
        self.tree_escalators.column('name', width=400)
        self.tree_escalators.column('level', width=150, anchor='center')
        self.tree_escalators.pack(pady=10, padx=10, fill='both', expand=True)
        self.update_escalators_table()
        btn_plot = ttk.Button(self.frame_escalators, text="Построить диаграммы",
                              command=self.plot_escalators_diagrams)
        btn_plot.pack(pady=10)

    def update_escalators_table(self):
        for item in self.tree_escalators.get_children():
            self.tree_escalators.delete(item)
        for esc in self.default_escalators:
            self.tree_escalators.insert('', 'end', values=(esc.name, f"{esc.technical_level:.4f}"))

    def plot_escalators_diagrams(self):
        create_bar_chart_relative(self.default_escalators, self.base_esc,
                                  title="Сравнение технического уровня эскалаторов (база = серия Н)")
        base_unified = unify_to_escalatorbase_characteristics(self.base_esc)
        unified_data = [(e.name, unify_to_escalatorbase_characteristics(e)) for e in self.default_escalators]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Энергопотребление (кВт·ч)", "Уровень шума (дБ)"],
                               title="Сравнение характеристик эскалаторов (относительно базового)")

    # ------------------- Вкладка эскалаторов (загрузка JSON) -------------------
    def setup_escalators_user_tab(self):
        lbl_info = ttk.Label(self.frame_escalators_user,
                             text="Загрузите JSON-файл с данными эскалаторов.\n"
                                  "Формат: список объектов с полями 'name' и 'characteristics'.\n"
                                  "Характеристики: Максимальная высота подъема (м), Скорость движения (м/с),\n"
                                  "Пропускная способность (чел/час), Энергопотребление (кВт·ч),\n"
                                  "Уровень шума (дБ), Срок службы (лет).")
        lbl_info.pack(pady=10)
        btn_load = ttk.Button(self.frame_escalators_user, text="Загрузить JSON", command=self.load_escalators_json)
        btn_load.pack(pady=5)
        columns = ('name', 'level')
        self.tree_escalators_user = ttk.Treeview(self.frame_escalators_user, columns=columns, show='headings', height=6)
        self.tree_escalators_user.heading('name', text='Название эскалатора')
        self.tree_escalators_user.heading('level', text='Технический уровень')
        self.tree_escalators_user.column('name', width=400)
        self.tree_escalators_user.column('level', width=150, anchor='center')
        self.tree_escalators_user.pack(pady=10, padx=10, fill='both', expand=True)
        self.btn_plot_escalators_user = ttk.Button(self.frame_escalators_user, text="Построить диаграммы по загруженным данным",
                                                   command=self.plot_escalators_user_diagrams, state='disabled')
        self.btn_plot_escalators_user.pack(pady=10)

    def load_escalators_json(self):
        filepath = filedialog.askopenfilename(
            title="Выберите JSON-файл",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not filepath:
            return
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать файл:\n{e}")
            return
        if not isinstance(data, list):
            messagebox.showerror("Ошибка", "JSON должен содержать список объектов.")
            return
        self.user_escalators.clear()
        for item in self.tree_escalators_user.get_children():
            self.tree_escalators_user.delete(item)
        for idx, item in enumerate(data):
            if not isinstance(item, dict) or 'name' not in item or 'characteristics' not in item:
                messagebox.showwarning("Предупреждение",
                                       f"Элемент {idx} пропущен: отсутствуют 'name' или 'characteristics'.")
                continue
            try:
                # Используем базовый класс EscalatorBase для создания объекта
                esc = EscalatorBase.from_dict(item)
                esc.calculate_technical_level()
                self.user_escalators.append(esc)
                self.tree_escalators_user.insert('', 'end', values=(esc.name, f"{esc.technical_level:.4f}"))
            except Exception as e:
                messagebox.showwarning("Предупреждение",
                                       f"Не удалось создать эскалатор из элемента {idx}:\n{e}")
        if self.user_escalators:
            self.btn_plot_escalators_user.config(state='normal')
            messagebox.showinfo("Готово", f"Загружено эскалаторов: {len(self.user_escalators)}")
        else:
            self.btn_plot_escalators_user.config(state='disabled')
            messagebox.showwarning("Внимание", "Не удалось загрузить ни одного эскалатора.")

    def plot_escalators_user_diagrams(self):
        if not self.user_escalators:
            messagebox.showwarning("Нет данных", "Сначала загрузите корректный JSON-файл.")
            return
        all_for_bar = [self.base_esc] + self.user_escalators
        create_bar_chart_relative(all_for_bar, self.base_esc,
                                  title="Сравнение технического уровня (пользовательские эскалаторы)")
        base_unified = unify_to_escalatorbase_characteristics(self.base_esc)
        unified_data = [(e.name, unify_to_escalatorbase_characteristics(e)) for e in self.user_escalators]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Энергопотребление (кВт·ч)", "Уровень шума (дБ)"],
                               title="Сравнение характеристик загруженных эскалаторов (база = серия Н)")

    # ------------------- Вкладка билетных автоматов (предустановленные) -------------------
    def setup_tvm_tab(self):
        columns = ('name', 'level')
        self.tree_tvm = ttk.Treeview(self.frame_tvm, columns=columns, show='headings', height=8)
        self.tree_tvm.heading('name', text='Название автомата')
        self.tree_tvm.heading('level', text='Технический уровень')
        self.tree_tvm.column('name', width=400)
        self.tree_tvm.column('level', width=150, anchor='center')
        self.tree_tvm.pack(pady=10, padx=10, fill='both', expand=True)
        self.update_tvm_table()
        btn_plot = ttk.Button(self.frame_tvm, text="Построить диаграммы",
                              command=self.plot_tvm_diagrams)
        btn_plot.pack(pady=10)

    def update_tvm_table(self):
        for item in self.tree_tvm.get_children():
            self.tree_tvm.delete(item)
        for tvm in self.default_tvm:
            self.tree_tvm.insert('', 'end', values=(tvm.name, f"{tvm.technical_level:.4f}"))

    def plot_tvm_diagrams(self):
        create_bar_chart_relative(self.default_tvm, self.base_tvm,
                                  title="Сравнение технического уровня билетных автоматов (база = БАМ-2)")
        base_unified = unify_to_tvm_characteristics(self.base_tvm, exclude_binary=True)
        unified_data = [(m.name, unify_to_tvm_characteristics(m, exclude_binary=True)) for m in self.default_tvm]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Скорость транзакции (сек)", "Энергопотребление (кВт·ч)"],
                               title="Сравнение характеристик билетных автоматов (без учёта бинарных признаков)")

    # ------------------- Вкладка билетных автоматов (загрузка JSON) -------------------
    def setup_tvm_user_tab(self):
        lbl_info = ttk.Label(self.frame_tvm_user,
                             text="Загрузите JSON-файл с данными билетных автоматов.\n"
                                  "Формат: список объектов с полями 'name' и 'characteristics'.\n"
                                  "Характеристики: Скорость транзакции (сек), Количество поддерживаемых типов билетов,\n"
                                  "Наличие приёма наличных (0/1), Наличие бесконтактной оплаты (0/1),\n"
                                  "Наличие биометрии (0/1), Наличие видеосвязи с оператором (0/1),\n"
                                  "Энергопотребление (кВт·ч), Срок службы (лет).")
        lbl_info.pack(pady=10)
        btn_load = ttk.Button(self.frame_tvm_user, text="Загрузить JSON", command=self.load_tvm_json)
        btn_load.pack(pady=5)
        columns = ('name', 'level')
        self.tree_tvm_user = ttk.Treeview(self.frame_tvm_user, columns=columns, show='headings', height=6)
        self.tree_tvm_user.heading('name', text='Название автомата')
        self.tree_tvm_user.heading('level', text='Технический уровень')
        self.tree_tvm_user.column('name', width=400)
        self.tree_tvm_user.column('level', width=150, anchor='center')
        self.tree_tvm_user.pack(pady=10, padx=10, fill='both', expand=True)
        self.btn_plot_tvm_user = ttk.Button(self.frame_tvm_user, text="Построить диаграммы по загруженным данным",
                                            command=self.plot_tvm_user_diagrams, state='disabled')
        self.btn_plot_tvm_user.pack(pady=10)

    def load_tvm_json(self):
        filepath = filedialog.askopenfilename(
            title="Выберите JSON-файл",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not filepath:
            return
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать файл:\n{e}")
            return
        if not isinstance(data, list):
            messagebox.showerror("Ошибка", "JSON должен содержать список объектов.")
            return
        self.user_tvm.clear()
        for item in self.tree_tvm_user.get_children():
            self.tree_tvm_user.delete(item)
        for idx, item in enumerate(data):
            if not isinstance(item, dict) or 'name' not in item or 'characteristics' not in item:
                messagebox.showwarning("Предупреждение",
                                       f"Элемент {idx} пропущен: отсутствуют 'name' или 'characteristics'.")
                continue
            try:
                tvm = TicketVendingMachine.from_dict(item)
                tvm.calculate_technical_level()
                self.user_tvm.append(tvm)
                self.tree_tvm_user.insert('', 'end', values=(tvm.name, f"{tvm.technical_level:.4f}"))
            except Exception as e:
                messagebox.showwarning("Предупреждение",
                                       f"Не удалось создать автомат из элемента {idx}:\n{e}")
        if self.user_tvm:
            self.btn_plot_tvm_user.config(state='normal')
            messagebox.showinfo("Готово", f"Загружено автоматов: {len(self.user_tvm)}")
        else:
            self.btn_plot_tvm_user.config(state='disabled')
            messagebox.showwarning("Внимание", "Не удалось загрузить ни одного автомата.")

    def plot_tvm_user_diagrams(self):
        if not self.user_tvm:
            messagebox.showwarning("Нет данных", "Сначала загрузите корректный JSON-файл.")
            return
        all_for_bar = [self.base_tvm] + self.user_tvm
        create_bar_chart_relative(all_for_bar, self.base_tvm,
                                  title="Сравнение технического уровня (пользовательские автоматы)")
        base_unified = unify_to_tvm_characteristics(self.base_tvm, exclude_binary=True)
        unified_data = [(m.name, unify_to_tvm_characteristics(m, exclude_binary=True)) for m in self.user_tvm]
        create_radial_relative(unified_data, base_unified,
                               inverse_keys=["Скорость транзакции (сек)", "Энергопотребление (кВт·ч)"],
                               title="Сравнение характеристик загруженных автоматов (без учёта бинарных признаков)")

    def setup_forecast_tab(self):
        # Обучаем все модели сразу при открытии вкладки
        self.forecast_model = PassengerForecast(resource_path("Metro.csv"))
        self.forecast_model.train_models()  # теперь этот метод выводит формулы и R²

        # Заголовок
        title = ttk.Label(self.frame_forecast, text="Прогноз пассажиропотока метро",
                        font=("Arial", 14, "bold"))
        title.pack(pady=10)

        # Блок с результатами обучения
        info_frame = ttk.LabelFrame(self.frame_forecast, text="Результаты обучения моделей")
        info_frame.pack(fill='x', padx=10, pady=10)

        # Текстовое поле для вывода R² и формул
        self.info_text = tk.Text(info_frame, height=10, width=80, state='disabled')
        self.info_text.pack(padx=5, pady=5)

        # Вывод результатов обучения в текстовое поле
        self.update_info_text()

        # Выбор степени модели
        degree_frame = ttk.Frame(self.frame_forecast)
        degree_frame.pack(fill='x', padx=10, pady=5)
        
        

        # Блок ввода признаков
        input_frame = ttk.LabelFrame(self.frame_forecast, text="Введите признаки для построения прогноза (используется полиномом 2-ой степени)")
        input_frame.pack(fill='x', padx=10, pady=10)

        # Температура
        ttk.Label(input_frame, text="Температура (°C)").grid(row=0, column=0, padx=5, pady=5)
        self.temp_entry = ttk.Entry(input_frame)
        self.temp_entry.grid(row=0, column=1, padx=5, pady=5)

        # Будний день
        ttk.Label(input_frame, text="Тип дня").grid(row=1, column=0, padx=5, pady=5)

        self.weekday_var = tk.StringVar()
        self.weekday_combo = ttk.Combobox(
            input_frame,
            textvariable=self.weekday_var,
            values=["Будний (1)", "Выходной (0)"],
            state="readonly",
            width=15
        )
        self.weekday_combo.current(0)
        self.weekday_combo.grid(row=1, column=1, padx=5, pady=5)

        # Массовое мероприятие
        ttk.Label(input_frame, text="Массовое мероприятие").grid(row=2, column=0, padx=5, pady=5)

        self.event_var = tk.StringVar()
        self.event_combo = ttk.Combobox(
            input_frame,
            textvariable=self.event_var,
            values=["Нет (0)", "Да (1)"],
            state="readonly",
            width=15
        )
        self.event_combo.current(0)
        self.event_combo.grid(row=2, column=1, padx=5, pady=5)

        # Частота поездов
        ttk.Label(input_frame, text="Частота поездов").grid(row=3, column=0, padx=5, pady=5)
        self.frequency_entry = ttk.Entry(input_frame)
        self.frequency_entry.grid(row=3, column=1, padx=5, pady=5)

        # Цена билета
        ttk.Label(input_frame, text="Цена билета").grid(row=4, column=0, padx=5, pady=5)
        self.price_entry = ttk.Entry(input_frame)
        self.price_entry.grid(row=4, column=1, padx=5, pady=5)

        # Кнопка прогноза
        btn_predict = ttk.Button(self.frame_forecast, text="Получить прогноз",
                                command=self.make_forecast)
        btn_predict.pack(pady=10)

        # Результат прогноза
        self.result_label = ttk.Label(self.frame_forecast, text="", font=("Arial", 12, "bold"))
        self.result_label.pack(pady=5)

        # Блок построения графика зависимости
        graph_frame = ttk.LabelFrame(self.frame_forecast, text="Построение зависимости")
        graph_frame.pack(fill='x', padx=10, pady=10)

        ttk.Label(graph_frame, text="Выберите изменяемый признак").grid(row=0, column=0, padx=5, pady=5)
        self.feature_combo = ttk.Combobox(graph_frame,
                                        values=['avg_temp_c', 'is_weekday', 'special_event',
                                                'train_frequency', 'ticket_price'],
                                        state='readonly')
        self.feature_combo.grid(row=0, column=1, padx=5, pady=5)
        self.feature_combo.current(0)

        # Начало интервала
        ttk.Label(graph_frame, text="Начало интервала").grid(row=1, column=0, padx=5, pady=5)
        self.range_start_entry = ttk.Entry(graph_frame)
        self.range_start_entry.grid(row=1, column=1, padx=5, pady=5)

        # Конец интервала
        ttk.Label(graph_frame, text="Конец интервала").grid(row=2, column=0, padx=5, pady=5)
        self.range_end_entry = ttk.Entry(graph_frame)
        self.range_end_entry.grid(row=2, column=1, padx=5, pady=5)

        # Кнопка графика
        btn_plot = ttk.Button(graph_frame, text="Построить график",
                            command=self.plot_dependency)
        btn_plot.grid(row=3, column=0, columnspan=2, pady=10)


    def update_info_text(self):
        self.info_text.config(state='normal')
        self.info_text.delete(1.0, tk.END)
        info = "Сравнение моделей:\n"
        for deg in [1, 2, 3]:
            _, r2, formula = self.forecast_model.models[deg]
            info += f"Степень {deg}: //R² = {r2:.4f}\n"
            info += f"Формула: {formula}\n\n"
        self.info_text.insert(tk.END, info)
        self.info_text.config(state='disabled')


    def make_forecast(self):
        try:
            degree = 2  # 1, 2 или 3
            # Получаем числовые значения из комбобоксов
            is_weekday = 1 if self.weekday_var.get() == "Будний (1)" else 0
            is_event = 1 if self.event_var.get() == "Да (1)" else 0
            
            prediction = self.forecast_model.predict(
                degree,
                float(self.temp_entry.get()),
                is_weekday,
                is_event,
                float(self.frequency_entry.get()),
                float(self.price_entry.get())
            )
            self.result_label.config(text=f"Прогноз числа пассажиров: {prediction:.2f} тыс. чел.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Некорректный ввод данных:\n{e}")
    def plot_dependency(self):
        """Построение графика зависимости для выбранного признака и степени."""
        try:
            feature_name = self.feature_combo.get()
            start = float(self.range_start_entry.get())
            end = float(self.range_end_entry.get())
            degree = self.degree_var.get()

            # Получаем числовые значения из комбобоксов
            is_weekday = 1 if self.weekday_var.get() == "Будний (1)" else 0
            is_event = 1 if self.event_var.get() == "Да (1)" else 0

            # Фиксированные значения (берутся из полей ввода как базовые, кроме варьируемого)
            fixed_data = {
                'avg_temp_c': float(self.temp_entry.get()),
                'is_weekday': is_weekday,
                'special_event': is_event,
                'train_frequency': float(self.frequency_entry.get()),
                'ticket_price': float(self.price_entry.get())
            }

            x_vals = np.linspace(start, end, 50)
            predictions = []

            # Получаем модель по степени
            model_data = self.forecast_model.models[degree]
            if degree == 1:
                model = model_data[0]  # LinearRegression
                for val in x_vals:
                    data = fixed_data.copy()
                    data[feature_name] = val
                    X_test = np.array([list(data.values())])
                    pred = model.predict(X_test)[0]
                    predictions.append(pred)
            else:
                model = model_data[0]  # Pipeline
                for val in x_vals:
                    data = fixed_data.copy()
                    data[feature_name] = val
                    X_test = np.array([list(data.values())])
                    pred = model.predict(X_test)[0]
                    predictions.append(pred)

            # Построение графика
            plt.figure(figsize=(10, 6))
            plt.plot(x_vals, predictions, linewidth=2)
            plt.xlabel(feature_name)
            plt.ylabel("Прогноз пассажиропотока")
            plt.title(f"Зависимость от {feature_name} (степень {degree})")
            plt.grid(True)
            plt.show()

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось построить график:\n{e}")
        
    def setup_optimization_tab(self):
        """Создаёт интерфейс для решения транспортной задачи."""
        # Основной контейнер с прокруткой
        canvas = tk.Canvas(self.frame_optimization)
        scrollbar = ttk.Scrollbar(self.frame_optimization, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        # Параметры задачи
        param_frame = ttk.LabelFrame(scrollable_frame, text="Параметры задачи")
        param_frame.pack(fill='x', padx=10, pady=10)

        ttk.Label(param_frame, text="Количество депо:").grid(row=0, column=0, padx=5, pady=5)
        self.depots_count = tk.IntVar(value=3)
        depots_spin = ttk.Spinbox(param_frame, from_=1, to=10, textvariable=self.depots_count, width=5, command=self.update_optimization_inputs)
        depots_spin.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(param_frame, text="Количество линий:").grid(row=0, column=2, padx=5, pady=5)
        self.lines_count = tk.IntVar(value=4)
        lines_spin = ttk.Spinbox(param_frame, from_=1, to=10, textvariable=self.lines_count, width=5, command=self.update_optimization_inputs)
        lines_spin.grid(row=0, column=3, padx=5, pady=5)

        # Таблица ограничений депо (A_ub, b_ub)
        self.depots_frame = ttk.LabelFrame(scrollable_frame, text="Ограничения депо (максимум поездов)")
        self.depots_frame.pack(fill='x', padx=10, pady=10)
        
        # Таблица требований линий (A_eq, b_eq)
        self.lines_frame = ttk.LabelFrame(scrollable_frame, text="Требования линий (необходимое количество)")
        self.lines_frame.pack(fill='x', padx=10, pady=10)
        
        # Таблица стоимостей
        self.cost_frame = ttk.LabelFrame(scrollable_frame, text="Матрица стоимостей (время подачи)")
        self.cost_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Кнопка решения
        btn_solve = ttk.Button(scrollable_frame, text="Решить задачу", command=self.solve_transport_problem)
        btn_solve.pack(pady=10)
        
        # Поле вывода результата
        self.result_text = tk.Text(scrollable_frame, height=15, width=80)
        self.result_text.pack(padx=10, pady=10, fill='both', expand=True)
        
        # Инициализация таблиц
        self.update_optimization_inputs()

    def update_optimization_inputs(self):
        """Динамически создаёт таблицы для ввода данных."""
        # Очистка старых виджетов
        for widget in self.depots_frame.winfo_children():
            widget.destroy()
        for widget in self.lines_frame.winfo_children():
            widget.destroy()
        for widget in self.cost_frame.winfo_children():
            widget.destroy()
        
        depots = self.depots_count.get()
        lines = self.lines_count.get()
        
        # Таблица ограничений депо: заголовок "Депо i" и поле ввода
        ttk.Label(self.depots_frame, text="Депо", font=('Arial', 10, 'bold')).grid(row=0, column=0, padx=5, pady=5)
        ttk.Label(self.depots_frame, text="Макс. поездов", font=('Arial', 10, 'bold')).grid(row=0, column=1, padx=5, pady=5)
        self.depot_entries = []
        for i in range(depots):
            ttk.Label(self.depots_frame, text=f"Депо {i+1}").grid(row=i+1, column=0, padx=5, pady=2)
            entry = ttk.Entry(self.depots_frame, width=10)
            entry.insert(0, "25" if i == 0 else ("20" if i == 1 else "18"))  # пример значений
            entry.grid(row=i+1, column=1, padx=5, pady=2)
            self.depot_entries.append(entry)
        
        # Таблица требований линий: заголовок "Линия j" и поле ввода
        ttk.Label(self.lines_frame, text="Линия", font=('Arial', 10, 'bold')).grid(row=0, column=0, padx=5, pady=5)
        ttk.Label(self.lines_frame, text="Требуется поездов", font=('Arial', 10, 'bold')).grid(row=0, column=1, padx=5, pady=5)
        self.line_entries = []
        default_reqs = [16, 14, 22, 11]
        for j in range(lines):
            ttk.Label(self.lines_frame, text=f"Линия {j+1}").grid(row=j+1, column=0, padx=5, pady=2)
            entry = ttk.Entry(self.lines_frame, width=10)
            if j < len(default_reqs):
                entry.insert(0, str(default_reqs[j]))
            else:
                entry.insert(0, "0")
            entry.grid(row=j+1, column=1, padx=5, pady=2)
            self.line_entries.append(entry)
        
        # Таблица стоимостей: матрица depots x lines
        self.cost_entries = []
        for i in range(depots):
            row_entries = []
            for j in range(lines):
                entry = ttk.Entry(self.cost_frame, width=8)
                # Пример значений из задачи
                example_vals = [[10,15,20,25], [18,12,14,16], [22,18,10,12]]
                if i < len(example_vals) and j < len(example_vals[i]):
                    default_val = example_vals[i][j]
                else:
                    default_val = 0
                entry.insert(0, str(default_val))
                entry.grid(row=i+1, column=j+1, padx=2, pady=2)
                row_entries.append(entry)
            self.cost_entries.append(row_entries)
        
        # Заголовки строк (депо) и столбцов (линии)
        ttk.Label(self.cost_frame, text="Депо\\Линия", font=('Arial', 10, 'bold')).grid(row=0, column=0, padx=5, pady=5)
        for j in range(lines):
            ttk.Label(self.cost_frame, text=f"Л{j+1}", font=('Arial', 10, 'bold')).grid(row=0, column=j+1, padx=2, pady=2)
        for i in range(depots):
            ttk.Label(self.cost_frame, text=f"Д{i+1}", font=('Arial', 10, 'bold')).grid(row=i+1, column=0, padx=2, pady=2)
    
    def solve_transport_problem(self):
        """Решает задачу линейного программирования на основе введённых данных."""
        try:
            depots = self.depots_count.get()
            lines = self.lines_count.get()
            
            # Сбор ограничений депо (b_ub)
            b_ub = []
            for entry in self.depot_entries:
                val = int(entry.get())
                if val < 0:
                    raise ValueError("Ограничения депо не могут быть отрицательными")
                b_ub.append(val)
            
            # Сбор требований линий (b_eq)
            b_eq = []
            for entry in self.line_entries:
                val = int(entry.get())
                if val < 0:
                    raise ValueError("Требования линий не могут быть отрицательными")
                b_eq.append(val)
            
            # Сбор матрицы стоимостей c (вектор длины depots*lines)
            c = []
            for i in range(depots):
                for j in range(lines):
                    val = float(self.cost_entries[i][j].get())
                    if val < 0:
                        raise ValueError("Стоимости не могут быть отрицательными")
                    c.append(val)
            
            # Построение матрицы A_ub (неравенства: сумма по линиям для каждого депо <= b_ub)
            # Каждая строка A_ub соответствует одному депо, имеет 1 для всех переменных этого депо
            A_ub = []
            for i in range(depots):
                row = [0] * (depots * lines)
                for j in range(lines):
                    row[i * lines + j] = 1
                A_ub.append(row)
            
            # Построение матрицы A_eq (равенства: сумма по депо для каждой линии == b_eq)
            A_eq = []
            for j in range(lines):
                row = [0] * (depots * lines)
                for i in range(depots):
                    row[i * lines + j] = 1
                A_eq.append(row)
            
            # Границы переменных: x_ij >= 0
            bounds = [(0, None)] * (depots * lines)
            
            # Решение
            
            result = linprog(c=c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method='highs')
            
            
            # Вывод результатов
            self.result_text.delete(1.0, tk.END)
            if result.success:
                self.result_text.insert(tk.END, "Оптимальное решение найдено!\n\n")
                self.result_text.insert(tk.END, f"Минимальная суммарная стоимость: {result.fun:.2f}\n")
                
                self.result_text.insert(tk.END, "Распределение поездов:\n")
                for i in range(depots):
                    for j in range(lines):
                        idx = i * lines + j
                        val = result.x[idx]
                        if val > 1e-6:  # печатаем ненулевые
                            self.result_text.insert(tk.END, f"  Депо {i+1} → Линия {j+1}: {val:.0f} поездов\n")
                # Проверка выполнения ограничений
                self.result_text.insert(tk.END, "\nПроверка ограничений:\n")
                for i in range(depots):
                    used = sum(result.x[i*lines + j] for j in range(lines))
                    self.result_text.insert(tk.END, f"  Депо {i+1}: использовано {used:.0f} из {b_ub[i]}\n")
                for j in range(lines):
                    supplied = sum(result.x[i*lines + j] for i in range(depots))
                    self.result_text.insert(tk.END, f"  Линия {j+1}: получено {supplied:.0f} из {b_eq[j]}\n")
                self.plot_optimization_results(depots, lines, result.x, b_ub, b_eq)
            else:
                self.result_text.insert(tk.END, "Решение не найдено.\n")
                self.result_text.insert(tk.END, f"Причина: {result.message}\n")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Некорректные данные или ошибка решения:\n{e}")
    def plot_optimization_results(self, depots, lines, x, b_ub, b_eq):

        # Вычисляем использованные поезда по депо
        used_depots = [0] * depots
        for i in range(depots):
            used_depots[i] = sum(x[i * lines + j] for j in range(lines))
        
        # Вычисляем полученные поезда по линиям
        supplied_lines = [0] * lines
        for j in range(lines):
            supplied_lines[j] = sum(x[i * lines + j] for i in range(depots))
        
        # Создаём фигуру с двумя подграфиками
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        
        # График для депо
        depots_indices = np.arange(depots)
        width = 0.35
        ax1.bar(depots_indices - width/2, used_depots, width, label='Использовано', color='steelblue')
        ax1.bar(depots_indices + width/2, b_ub, width, label='Доступно', color='lightcoral')
        ax1.set_xlabel('Депо')
        ax1.set_ylabel('Количество поездов')
        ax1.set_title('Загрузка депо')
        ax1.set_xticks(depots_indices)
        ax1.set_xticklabels([f'Д{i+1}' for i in range(depots)])
        ax1.legend()
        # Добавляем значения на столбцы
        for i, (used, avail) in enumerate(zip(used_depots, b_ub)):
            ax1.text(i - width/2, used + 0.5, f'{int(used)}', ha='center', va='bottom')
            ax1.text(i + width/2, avail + 0.5, f'{int(avail)}', ha='center', va='bottom')
        
        # График для линий
        lines_indices = np.arange(lines)
        ax2.bar(lines_indices - width/2, supplied_lines, width, label='Получено', color='steelblue')
        ax2.bar(lines_indices + width/2, b_eq, width, label='Требуется', color='lightcoral')
        ax2.set_xlabel('Линии')
        ax2.set_ylabel('Количество поездов')
        ax2.set_title('Обеспечение линий')
        ax2.set_xticks(lines_indices)
        ax2.set_xticklabels([f'Л{j+1}' for j in range(lines)])
        ax2.legend()
        for j, (supp, req) in enumerate(zip(supplied_lines, b_eq)):
            ax2.text(j - width/2, supp + 0.5, f'{int(supp)}', ha='center', va='bottom')
            ax2.text(j + width/2, req + 0.5, f'{int(req)}', ha='center', va='bottom')
        
        plt.suptitle('Результаты оптимизации распределения поездов')
        plt.tight_layout()
        plt.show()

# ========== Запуск ==========
def main():
    root = tk.Tk()
    app = TransportComparisonApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()