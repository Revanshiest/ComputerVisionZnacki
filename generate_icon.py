from PIL import Image, ImageDraw

def create_icon():
    # Создаем прозрачный холст
    img = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Рисуем стильный темный круг с красной рамкой (как в нашем приложении)
    draw.ellipse([10, 10, 246, 246], fill=(36, 36, 36), outline=(220, 53, 69), width=15)
    
    # Добавляем внутреннее кольцо (в стиле объектива камеры)
    draw.ellipse([50, 50, 206, 206], fill=(50, 50, 50), outline=(100, 100, 100), width=4)
    
    # Сохраняем в формат иконки со всеми нужными размерами
    img.save('icon.ico', format='ICO', sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
    print("Иконка icon.ico успешно создана!")

if __name__ == "__main__":
    create_icon()
