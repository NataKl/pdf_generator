#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для генерации PDF-документов из данных (CSV/JSON) и HTML-шаблонов.
"""

import os
import json
import csv
import sys
import platform
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

try:
    import pandas as pd
except ImportError:
    pd = None

try:
    from weasyprint import HTML
    from weasyprint.text.fonts import FontConfiguration
except ImportError:
    print("Ошибка: библиотека WeasyPrint не установлена.")
    print("Установите её командой: pip install weasyprint")
    sys.exit(1)


class PDFGenerator:
    """Класс для генерации PDF из данных и HTML-шаблонов."""
    
    def __init__(self, data_dir: str = "data", templates_dir: str = "templates", output_dir: str = "output"):
        """
        Инициализация генератора PDF.
        
        Args:
            data_dir: Директория с файлами данных (CSV/JSON)
            templates_dir: Директория с HTML-шаблонами
            output_dir: Директория для сохранения PDF
        """
        self.data_dir = Path(data_dir)
        self.templates_dir = Path(templates_dir)
        self.output_dir = Path(output_dir)
        
        # Создаем директории, если их нет
        self.data_dir.mkdir(exist_ok=True)
        self.templates_dir.mkdir(exist_ok=True)
        self.output_dir.mkdir(exist_ok=True)
        
        # Настройка шрифта для кириллицы
        # WeasyPrint по умолчанию использует DejaVu Sans, который поддерживает кириллицу
        self.font_config = FontConfiguration()
        self.css_font = """
        @page {
            margin: 2cm;
        }
        body {
            font-family: 'DejaVu Sans', Arial, sans-serif;
            font-size: 12pt;
            line-height: 1.6;
        }
        """
    
    def get_data_files(self) -> List[Path]:
        """Получить список всех CSV и JSON файлов в директории данных."""
        data_files = []
        
        if not self.data_dir.exists():
            return data_files
        
        for ext in ['*.csv', '*.json']:
            data_files.extend(self.data_dir.glob(ext))
        
        return sorted(data_files)
    
    def get_template_files(self) -> List[Path]:
        """Получить список всех HTML-шаблонов."""
        template_files = []
        
        if not self.templates_dir.exists():
            return template_files
        
        template_files = list(self.templates_dir.glob('*.html'))
        return sorted(template_files)
    
    def read_csv_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Читает CSV файл и возвращает список словарей.
        
        Args:
            file_path: Путь к CSV файлу
            
        Returns:
            Список словарей с данными
        """
        try:
            if pd is not None:
                df = pd.read_csv(file_path, encoding='utf-8')
                return df.to_dict('records')
            else:
                # Используем стандартную библиотеку csv
                data = []
                with open(file_path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        data.append(dict(row))
                return data
        except Exception as e:
            print(f"Ошибка при чтении CSV файла: {e}")
            return []
    
    def read_json_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Читает JSON файл и возвращает список словарей.
        
        Args:
            file_path: Путь к JSON файлу
            
        Returns:
            Список словарей с данными
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                # Если это список, возвращаем как есть
                if isinstance(data, list):
                    return data
                # Если это словарь, оборачиваем в список
                elif isinstance(data, dict):
                    return [data]
                else:
                    return []
        except Exception as e:
            print(f"Ошибка при чтении JSON файла: {e}")
            return []
    
    def read_data_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Читает файл данных (CSV или JSON) в зависимости от расширения.
        
        Args:
            file_path: Путь к файлу
            
        Returns:
            Список словарей с данными
        """
        if file_path.suffix.lower() == '.csv':
            return self.read_csv_file(file_path)
        elif file_path.suffix.lower() == '.json':
            return self.read_json_file(file_path)
        else:
            return []
    
    def get_invoice_ids(self, data: List[Dict[str, Any]]) -> List[str]:
        """
        Извлекает список уникальных invoice_id из данных.
        
        Args:
            data: Список словарей с данными
            
        Returns:
            Список invoice_id
        """
        invoice_ids = []
        for record in data:
            # Пробуем разные варианты названий полей
            invoice_id = (
                record.get('invoice_id') or 
                record.get('invoice_number') or
                record.get('invoiceId') or 
                record.get('invoice-id') or
                record.get('invoice-number') or
                record.get('id') or
                record.get('ID')
            )
            if invoice_id and str(invoice_id) not in invoice_ids:
                invoice_ids.append(str(invoice_id))
        return sorted(invoice_ids)
    
    def find_records_by_invoice_id(self, data: List[Dict[str, Any]], invoice_id: str) -> List[Dict[str, Any]]:
        """
        Находит все записи по invoice_id (может быть несколько позиций в одном счете).
        
        Args:
            data: Список словарей с данными
            invoice_id: ID счета для поиска
            
        Returns:
            Список словарей с данными
        """
        records = []
        for record in data:
            invoice_id_field = (
                record.get('invoice_id') or 
                record.get('invoice_number') or
                record.get('invoiceId') or 
                record.get('invoice-id') or
                record.get('invoice-number') or
                record.get('id') or
                record.get('ID')
            )
            if str(invoice_id_field) == str(invoice_id):
                records.append(record)
        return records
    
    def find_record_by_invoice_id(self, data: List[Dict[str, Any]], invoice_id: str) -> Optional[Dict[str, Any]]:
        """
        Находит первую запись по invoice_id (для обратной совместимости).
        
        Args:
            data: Список словарей с данными
            invoice_id: ID счета для поиска
            
        Returns:
            Словарь с данными или None
        """
        records = self.find_records_by_invoice_id(data, invoice_id)
        return records[0] if records else None
    
    def render_template(self, template_path: Path, records: List[Dict[str, Any]]) -> str:
        """
        Подставляет данные в HTML-шаблон.
        
        Args:
            template_path: Путь к HTML-шаблону
            records: Список словарей с данными (может быть несколько позиций для одного счета)
            
        Returns:
            HTML-строка с подставленными данными
        """
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                template = f.read()
            
            if not records:
                return template
            
            # Берем первую запись для общих данных (invoice_number, client_name и т.д.)
            first_record = records[0]
            
            # Подготовка данных: обрабатываем все позиции
            processed_records = []
            for record in records:
                processed_records.append(self.prepare_template_data(record))
            
            # Сначала заменяем строки таблицы (до замены общих данных)
            import re
            # Генерируем HTML для всех позиций
            rows_html = ""
            for rec in processed_records:
                row_html = f"""                    <tr>
                        <td>{rec.get('product', '')}</td>
                        <td class="text-right">{rec.get('qty', '')}</td>
                        <td class="text-right">{rec.get('price', '')}</td>
                        <td class="text-right">{rec.get('line_total', '')}</td>
                    </tr>
"""
                rows_html += row_html
            
            # Ищем и заменяем содержимое tbody (все строки между <tbody> и </tbody>)
            # Паттерн для поиска всего содержимого tbody, включая строки с плейсхолдерами
            tbody_pattern = r'(<tbody>\s*)(.*?)(\s*</tbody>)'
            
            def replace_tbody(match):
                return match.group(1) + rows_html + match.group(3)
            
            template = re.sub(tbody_pattern, replace_tbody, template, flags=re.IGNORECASE | re.MULTILINE | re.DOTALL)
            
            # Общие данные из первой записи
            common_data = processed_records[0].copy()
            
            # Вычисляем итоги по всем позициям
            total_subtotal = sum(self._safe_float(rec.get('line_total', 0)) for rec in processed_records)
            total_tax = sum(self._safe_float(rec.get('tax_amount', 0)) for rec in processed_records)
            total_amount = total_subtotal + total_tax
            
            common_data['subtotal'] = f"{total_subtotal:.2f}"
            common_data['tax_amount'] = f"{total_tax:.2f}"
            common_data['total'] = f"{total_amount:.2f}"
            
            # Подстановка общих данных
            for key, value in common_data.items():
                # Варианты плейсхолдеров: {{key}}, {{ key }}, { {key} }, { { key } }
                patterns = [
                    f"{{{{{key}}}}}",      # {{key}}
                    f"{{{{ {key} }}}}",    # {{ key }}
                    f"{{{{ {key}}}}}",     # {{ key}}
                    f"{{{{{key} }}}}",     # {{key }}
                ]
                for pattern in patterns:
                    template = template.replace(pattern, str(value))
            
            return template
        except Exception as e:
            print(f"Ошибка при рендеринге шаблона: {e}")
            import traceback
            traceback.print_exc()
            return ""
    
    def prepare_template_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Подготавливает данные для подстановки в шаблон:
        - Маппинг названий полей
        - Вычисление недостающих полей
        
        Args:
            data: Исходные данные из CSV/JSON
            
        Returns:
            Обработанный словарь данных
        """
        processed = dict(data)
        
        # Маппинг полей: CSV -> шаблон
        field_mapping = {
            'item': 'product',
            'quantity': 'qty',
            'invoice_number': 'invoice_number',  # уже правильно
            'client_number': 'client_number',    # уже правильно
            'client_name': 'client_name',        # уже правильно
            'price': 'price',                    # уже правильно
        }
        
        # Применяем маппинг
        for old_key, new_key in field_mapping.items():
            if old_key in processed and old_key != new_key:
                processed[new_key] = processed[old_key]
        
        # Вычисляем недостающие поля
        # line_total = price * quantity
        price = self._safe_float(processed.get('price', 0))
        qty = self._safe_float(processed.get('qty') or processed.get('quantity') or 1)
        line_total = price * qty
        processed['line_total'] = f"{line_total:.2f}"
        
        # subtotal = line_total (для одной позиции)
        subtotal = line_total
        processed['subtotal'] = f"{subtotal:.2f}"
        
        # tax_amount (по умолчанию 0, можно вычислить если есть налог)
        tax_rate = self._safe_float(processed.get('tax_rate', 0))
        tax_amount = subtotal * (tax_rate / 100) if tax_rate > 0 else 0
        processed['tax_amount'] = f"{tax_amount:.2f}"
        
        # total = subtotal + tax_amount
        total = subtotal + tax_amount
        processed['total'] = f"{total:.2f}"
        
        # Форматируем числовые поля
        if 'price' in processed:
            processed['price'] = f"{self._safe_float(processed['price']):.2f}"
        if 'qty' in processed:
            processed['qty'] = str(int(self._safe_float(processed['qty'])))
        elif 'quantity' in processed:
            processed['qty'] = str(int(self._safe_float(processed['quantity'])))
        
        # Даты (если нет в данных, используем текущую дату)
        from datetime import timedelta
        if 'invoice_date' not in processed:
            processed['invoice_date'] = datetime.now().strftime('%d.%m.%Y')
        if 'due_date' not in processed:
            # Срок оплаты через 30 дней
            due_date = datetime.now() + timedelta(days=30)
            processed['due_date'] = due_date.strftime('%d.%m.%Y')
        
        return processed
    
    def _safe_float(self, value: Any) -> float:
        """Безопасное преобразование в float."""
        try:
            if value is None:
                return 0.0
            if isinstance(value, (int, float)):
                return float(value)
            # Убираем пробелы и запятые (для русских чисел)
            str_value = str(value).replace(' ', '').replace(',', '.')
            return float(str_value)
        except (ValueError, TypeError):
            return 0.0
    
    def generate_pdf(self, html_content: str, output_path: Path) -> Path:
        """
        Генерирует PDF из HTML-контента.
        
        Args:
            html_content: HTML-контент
            output_path: Путь для сохранения PDF
            
        Returns:
            Путь к созданному PDF файлу
        """
        try:
            # Добавляем CSS для поддержки кириллицы
            # Если HTML уже содержит полную структуру, добавляем CSS в head
            if html_content.strip().startswith('<!DOCTYPE') or html_content.strip().startswith('<html'):
                # Пытаемся вставить CSS в существующий <head> или <style>
                if '<head>' in html_content and '</head>' in html_content:
                    # Добавляем CSS в существующий head
                    if '<style>' in html_content:
                        # Добавляем перед закрывающим </style>
                        html_string = html_content.replace('</style>', f'\n{self.css_font}\n</style>', 1)
                    else:
                        # Добавляем style в head
                        html_string = html_content.replace('</head>', f'<style>{self.css_font}</style>\n</head>', 1)
                else:
                    html_string = html_content
            else:
                # Обертываем в полную HTML структуру
                html_string = f"""
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset="UTF-8">
                    <style>
                        {self.css_font}
                    </style>
                </head>
                <body>
                    {html_content}
                </body>
                </html>
                """
            
            HTML(string=html_string).write_pdf(
                output_path,
                font_config=self.font_config
            )
            print(f"✓ PDF успешно создан: {output_path}")
            return output_path
        except PermissionError as e:
            # Если файл заблокирован (открыт в другой программе), создаем файл с уникальным именем
            print(f"⚠ Файл {output_path.name} заблокирован (возможно, открыт в другой программе).")
            print("Создаю файл с уникальным именем...")
            
            # Создаем уникальное имя файла с timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = output_path.stem
            new_filename = f"{base_name}_{timestamp}.pdf"
            new_output_path = output_path.parent / new_filename
            
            try:
                HTML(string=html_string).write_pdf(
                    new_output_path,
                    font_config=self.font_config
                )
                print(f"✓ PDF успешно создан: {new_output_path}")
                return new_output_path
            except Exception as e2:
                print(f"Ошибка при создании PDF с уникальным именем: {e2}")
                raise
        except Exception as e:
            print(f"Ошибка при генерации PDF: {e}")
            raise
    
    def open_pdf(self, pdf_path: Path):
        """
        Открывает PDF в системной программе.
        
        Args:
            pdf_path: Путь к PDF файлу
        """
        try:
            system = platform.system()
            if system == 'Windows':
                os.startfile(str(pdf_path))
            elif system == 'Darwin':  # macOS
                os.system(f'open "{pdf_path}"')
            elif system == 'Linux':
                os.system(f'xdg-open "{pdf_path}"')
            else:
                print(f"Не удалось автоматически открыть PDF на системе {system}")
        except Exception as e:
            print(f"Ошибка при открытии PDF: {e}")
    
    def display_menu(self, items: List[Any], title: str) -> Optional[int]:
        """
        Отображает меню выбора и возвращает выбранный индекс.
        
        Args:
            items: Список элементов для выбора
            title: Заголовок меню
            
        Returns:
            Индекс выбранного элемента или None
        """
        if not items:
            print(f"\n{title}: нет доступных элементов")
            return None
        
        print(f"\n{'='*60}")
        print(f"{title}:")
        print(f"{'='*60}")
        
        for i, item in enumerate(items, 1):
            print(f"  {i}. {item}")
        
        print(f"{'='*60}")
        
        while True:
            try:
                choice = input(f"Выберите номер (1-{len(items)}): ").strip()
                if not choice:
                    continue
                
                index = int(choice) - 1
                if 0 <= index < len(items):
                    return index
                else:
                    print(f"Пожалуйста, введите число от 1 до {len(items)}")
            except ValueError:
                print("Пожалуйста, введите корректное число")
            except KeyboardInterrupt:
                print("\n\nОперация отменена пользователем.")
                return None
    
    def run(self):
        """Основной метод для запуска приложения."""
        print("\n" + "="*60)
        print("ГЕНЕРАТОР PDF-ДОКУМЕНТОВ")
        print("="*60)
        
        # Получаем списки файлов
        data_files = self.get_data_files()
        template_files = self.get_template_files()
        
        # Выводим доступные файлы
        print("\nДоступные файлы с данными:")
        if data_files:
            for i, file in enumerate(data_files, 1):
                print(f"  {i}. {file.name}")
        else:
            print("  (нет доступных файлов)")
        
        print("\nДоступные HTML-шаблоны:")
        if template_files:
            for i, template in enumerate(template_files, 1):
                print(f"  {i}. {template.name}")
        else:
            print("  (нет доступных шаблонов)")
        
        # Выбор файла данных
        data_index = self.display_menu(
            [f.name for f in data_files],
            "Выберите файл с данными"
        )
        if data_index is None:
            return
        
        selected_data_file = data_files[data_index]
        
        # Выбор шаблона
        template_index = self.display_menu(
            [f.name for f in template_files],
            "Выберите HTML-шаблон"
        )
        if template_index is None:
            return
        
        selected_template = template_files[template_index]
        
        # Читаем данные
        print(f"\nЧтение данных из {selected_data_file.name}...")
        data = self.read_data_file(selected_data_file)
        
        if not data:
            print("Ошибка: не удалось прочитать данные или файл пуст.")
            return
        
        # Получаем список invoice_id
        invoice_ids = self.get_invoice_ids(data)
        
        if not invoice_ids:
            print("Ошибка: не найдено ни одного invoice_id в данных.")
            print("Доступные поля в первой записи:", list(data[0].keys()) if data else [])
            return
        
        # Выбор invoice_id
        invoice_index = self.display_menu(
            invoice_ids,
            "Выберите invoice_id для генерации PDF"
        )
        if invoice_index is None:
            return
        
        selected_invoice_id = invoice_ids[invoice_index]
        
        # Находим все записи с этим invoice_id (может быть несколько позиций)
        records = self.find_records_by_invoice_id(data, selected_invoice_id)
        
        if not records:
            print(f"Ошибка: не найдена запись с invoice_id = {selected_invoice_id}")
            return
        
        print(f"Найдено позиций для счета {selected_invoice_id}: {len(records)}")
        
        # Рендерим шаблон
        print(f"\nЧтение шаблона {selected_template.name}...")
        print("Подстановка данных в шаблон...")
        html_content = self.render_template(selected_template, records)
        
        if not html_content:
            print("Ошибка: не удалось обработать шаблон.")
            return
        
        # Генерируем PDF
        output_filename = f"invoice_{selected_invoice_id}.pdf"
        output_path = self.output_dir / output_filename
        
        print(f"\nГенерация PDF...")
        try:
            final_output_path = self.generate_pdf(html_content, output_path)
            
            # Открываем PDF
            print(f"Открытие PDF...")
            self.open_pdf(final_output_path)
            print(f"\n✓ Готово! PDF сохранен в: {final_output_path}")
        except Exception as e:
            print(f"\n⚠ Не удалось создать или открыть PDF: {e}")


def main():
    """Точка входа в программу."""
    try:
        generator = PDFGenerator()
        generator.run()
    except KeyboardInterrupt:
        print("\n\nПрограмма прервана пользователем. До свидания!")
    except Exception as e:
        print(f"\nПроизошла ошибка: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

