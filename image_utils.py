from PIL import Image, ImageFilter, ImageDraw

def extract_canvas_image(original_image, scale, offset_x, offset_y, canvas_size=650):
    """
    Вырезает финальный квадрат 650x650 на основе того, как пользователь 
    расположил картинку в Canvas. Применяет Bleed Fill для пустых углов.
    """
    # 1. Масштабируем оригинал
    new_w = int(original_image.width * scale)
    new_h = int(original_image.height * scale)
    scaled_img = original_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
    
    # 2. Создаем финальный холст 650x650
    final_img = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
    
    # 3. Bleed Fill (Заливка пустых краев)
    # Берем оригинал, сжимаем до 650x650 без сохранения пропорций и ОЧЕНЬ сильно размываем.
    # Это создаст красивый фоновый градиент, совпадающий по цветам с краями фото.
    bg = original_image.resize((canvas_size, canvas_size), Image.Resampling.LANCZOS)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=40))
    final_img.paste(bg, (0, 0))
    
    # 4. Накладываем картинку пользователя поверх фона по нужным координатам
    if scaled_img.mode == "RGBA":
        final_img.paste(scaled_img, (int(offset_x), int(offset_y)), scaled_img)
    else:
        final_img.paste(scaled_img, (int(offset_x), int(offset_y)))
        
    # 5. Делаем картинку круглой (углы делаем белыми, как бумага)
    circle_mask = Image.new("L", (canvas_size, canvas_size), 0)
    ImageDraw.Draw(circle_mask).ellipse([0, 0, canvas_size, canvas_size], fill=255)
    
    white_bg = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
    white_bg.paste(final_img, (0, 0), circle_mask)
    
    return white_bg
