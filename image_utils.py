from PIL import Image, ImageFilter, ImageDraw

def get_dominant_color(img):
    img = img.copy()
    img.thumbnail((150, 150))
    q = img.quantize(colors=16)
    palette = q.getpalette()
    counts = q.getcolors(150*150)
    most_frequent_idx = max(counts, key=lambda x: x[0])[1]
    idx = most_frequent_idx * 3
    return tuple(palette[idx:idx+3])

def extract_canvas_image(original_image, scale, offset_x, offset_y, canvas_size=650, bg_strategy="mirror"):
    """
    Вырезает финальный квадрат 650x650 на основе того, как пользователь 
    расположил картинку в Canvas. Применяет Bleed Fill для пустых углов.
    """
    # 1. Масштабируем оригинал
    new_w = int(original_image.width * scale)
    new_h = int(original_image.height * scale)
    scaled_img = original_image.resize((new_w, new_h), Image.Resampling.LANCZOS)
    
    import math
    
    # 2. Создаем финальный холст 650x650
    final_img = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
    
    # 3. Bleed Fill
    if bg_strategy == "mirror":
        bg = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
        
        try:
            img_h = scaled_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            img_v = scaled_img.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            img_hv = img_h.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        except AttributeError:
            img_h = scaled_img.transpose(Image.FLIP_LEFT_RIGHT)
            img_v = scaled_img.transpose(Image.FLIP_TOP_BOTTOM)
            img_hv = img_h.transpose(Image.FLIP_TOP_BOTTOM)
            
        min_i = math.floor(-offset_x / new_w)
        max_i = math.ceil((canvas_size - offset_x) / new_w)
        min_j = math.floor(-offset_y / new_h)
        max_j = math.ceil((canvas_size - offset_y) / new_h)
        
        for i in range(min_i, max_i + 1):
            for j in range(min_j, max_j + 1):
                flip_x = abs(i) % 2 == 1
                flip_y = abs(j) % 2 == 1
                
                if not flip_x and not flip_y:
                    tile = scaled_img
                elif flip_x and not flip_y:
                    tile = img_h
                elif not flip_x and flip_y:
                    tile = img_v
                else:
                    tile = img_hv
                    
                x = int(offset_x + i * new_w)
                y = int(offset_y + j * new_h)
                
                if tile.mode == "RGBA":
                    bg.paste(tile, (x, y), tile)
                else:
                    bg.paste(tile, (x, y))
                    
        bg = bg.filter(ImageFilter.GaussianBlur(radius=8))
        final_img.paste(bg, (0, 0))
        
    elif bg_strategy == "replicate":
        bg = Image.new("RGB", (canvas_size, canvas_size), (255, 255, 255))
        ix, iy = int(offset_x), int(offset_y)
        iw, ih = new_w, new_h
        
        # Верхняя пустота
        if iy > 0:
            top_edge = scaled_img.crop((0, 0, iw, 1))
            top_fill = top_edge.resize((iw, iy), Image.Resampling.NEAREST)
            bg.paste(top_fill, (ix, 0))
            
        # Нижняя пустота
        if iy + ih < canvas_size:
            bottom_edge = scaled_img.crop((0, ih-1, iw, ih))
            fill_h = canvas_size - (iy + ih)
            bottom_fill = bottom_edge.resize((iw, fill_h), Image.Resampling.NEAREST)
            bg.paste(bottom_fill, (ix, iy + ih))
            
        # Левая пустота
        if ix > 0:
            left_edge = scaled_img.crop((0, 0, 1, ih))
            left_fill = left_edge.resize((ix, ih), Image.Resampling.NEAREST)
            bg.paste(left_fill, (0, iy))
            
        # Правая пустота
        if ix + iw < canvas_size:
            right_edge = scaled_img.crop((iw-1, 0, iw, ih))
            fill_w = canvas_size - (ix + iw)
            right_fill = right_edge.resize((fill_w, ih), Image.Resampling.NEAREST)
            bg.paste(right_fill, (ix + iw, iy))
            
        # Углы
        if ix > 0 and iy > 0:
            tl_pixel = scaled_img.crop((0, 0, 1, 1))
            tl_fill = tl_pixel.resize((ix, iy), Image.Resampling.NEAREST)
            bg.paste(tl_fill, (0, 0))
            
        if ix + iw < canvas_size and iy > 0:
            tr_pixel = scaled_img.crop((iw-1, 0, iw, 1))
            tr_fill = tr_pixel.resize((canvas_size - (ix + iw), iy), Image.Resampling.NEAREST)
            bg.paste(tr_fill, (ix + iw, 0))
            
        if ix > 0 and iy + ih < canvas_size:
            bl_pixel = scaled_img.crop((0, ih-1, 1, ih))
            bl_fill = bl_pixel.resize((ix, canvas_size - (iy + ih)), Image.Resampling.NEAREST)
            bg.paste(bl_fill, (0, iy + ih))
            
        if ix + iw < canvas_size and iy + ih < canvas_size:
            br_pixel = scaled_img.crop((iw-1, ih-1, iw, ih))
            br_fill = br_pixel.resize((canvas_size - (ix + iw), canvas_size - (iy + ih)), Image.Resampling.NEAREST)
            bg.paste(br_fill, (ix + iw, iy + ih))
            
        final_img.paste(bg, (0, 0))

    elif bg_strategy == "blur":
        bg = original_image.resize((canvas_size, canvas_size), Image.Resampling.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(radius=40))
        final_img.paste(bg, (0, 0))
        
    elif bg_strategy == "solid":
        dom_color = get_dominant_color(original_image)
        bg = Image.new("RGB", (canvas_size, canvas_size), dom_color)
        final_img.paste(bg, (0, 0))
    
    # 4. Накладываем саму картинку пользователя поверх фона (без размытия, чтобы она была четкой)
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
