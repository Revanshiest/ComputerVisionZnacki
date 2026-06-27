from PIL import Image, ImageDraw
import os

def create_a4_page(images):
    """
    Создает лист A4 при 300 DPI (2480x3508 px) и размещает на нем 
    до 15 квадратных изображений (сетка 3 столбца x 5 строк).
    Добавляет черный контур вокруг каждого значка для удобства вырезания.
    """
    # A4, 300 DPI, Белый фон
    page = Image.new("RGB", (2480, 3508), "white")
    draw = ImageDraw.Draw(page)
    
    badge_size = 650
    gap_x = 50 # Отступ между столбцами
    gap_y = 30 # Отступ между строками
    
    # Математика: 3 столбца = 3*650 + 2*50 = 2050. (2480 - 2050) / 2 = 215
    margin_x = 215
    # Математика: 5 строк = 5*650 + 4*30 = 3370. (3508 - 3370) / 2 = 69
    margin_y = 69
    
    for i, img in enumerate(images):
        if i >= 15:
            break
            
        row = i // 3
        col = i % 3
        
        x = margin_x + col * (badge_size + gap_x)
        y = margin_y + row * (badge_size + gap_y)
        
        # Вставляем саму картинку значка (650x650)
        page.paste(img, (x, y))
        
        # Рисуем тонкий черный контур круга (линия реза)
        draw.ellipse([x, y, x + badge_size, y + badge_size], outline="black", width=2)
        
    return page

def save_to_pdf(all_images, output_path="badges_print.pdf"):
    """
    Генерирует многостраничный PDF-файл из всех подтвержденных значков.
    """
    if not all_images:
        return False
        
    pages = []
    # Разбиваем картинки на страницы по 15 штук
    for i in range(0, len(all_images), 15):
        batch = all_images[i:i+15]
        pages.append(create_a4_page(batch))
        
    if pages:
        # Библиотека Pillow умеет сохранять списки изображений в один многостраничный PDF
        pages[0].save(
            output_path, 
            "PDF", 
            resolution=300.0, 
            save_all=True, 
            append_images=pages[1:]
        )
        return True
    return False
