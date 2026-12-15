# Preregistro PP (modelo punto a punto), escrito antes de mirar resultados — 15/12
Modelo: probabilidad de punto por partido (incierta) y por set; marcador exacto de set con deuce; partido al mejor de 7
por programación dinámica; aprende del marcador ya jugado. Parámetros ajustados solo con semanas anteriores.
Variantes (fijas): PP solo; azul C1; C1 + PP como rasgo.
Pasa solo si, al MISMO número de apuestas (150/día, umbral de la semana anterior), supera a C1 en acierto Y
rendimiento en W49 y en W50 por separado, y en pérdida logarítmica. Si no, no se despliega.
