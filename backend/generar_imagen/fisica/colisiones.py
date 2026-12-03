"""Funciones puras de geometría y resolución de colisiones 2D en coma flotante."""

EPSILON = 1e-6


def aabb_colisiona(ax, ay, aw, ah, bx, by, bw, bh, eps=EPSILON):
    """Retorna True si dos rectángulos AABB se solapan estrictamente (más allá de eps)."""
    return (
        (ax + eps < bx + bw)
        and (bx + eps < ax + aw)
        and (ay + eps < by + bh)
        and (by + eps < ay + ah)
    )


def circulo_aabb_colisiona(cx, cy, radio, rx, ry, rw, rh):
    """Retorna True si un círculo centrado en (cx, cy) intersecta un rectángulo AABB."""
    mas_cercano_x = max(rx, min(cx, rx + rw))
    mas_cercano_y = max(ry, min(cy, ry + rh))
    dx = cx - mas_cercano_x
    dy = cy - mas_cercano_y
    return (dx * dx + dy * dy) < (radio * radio)


def segmento_intersecta_aabb(x1, y1, x2, y2, rx, ry, rw, rh):
    """Retorna True si el segmento recto (x1, y1)-(x2, y2) cruza el rectángulo (rx, ry, rw, rh)."""
    t_min = 0.0
    t_max = 1.0
    dx = x2 - x1
    dy = y2 - y1

    for p, q in (
        (-dx, x1 - rx),
        (dx, (rx + rw) - x1),
        (-dy, y1 - ry),
        (dy, (ry + rh) - y1),
    ):
        if abs(p) <= EPSILON:
            if q < 0.0:
                return False
        else:
            t = q / p
            if p < 0.0:
                if t > t_max:
                    return False
                if t > t_min:
                    t_min = t
            else:
                if t < t_min:
                    return False
                if t < t_max:
                    t_max = t
    return t_min <= t_max


def hay_linea_vision_despejada(x1, y1, x2, y2, obstaculos):
    """Retorna True si ningún obstáculo de la lista intercepta la recta entre (x1, y1) y (x2, y2)."""
    if not obstaculos:
        return True
    for ox, oy, ow, oh in obstaculos:
        if segmento_intersecta_aabb(x1, y1, x2, y2, ox, oy, ow, oh):
            return False
    return True


def colisiona_con_obstaculos(x, y, w, h, obstaculos, limites=None):
    """Verifica si el rectángulo (x, y, w, h) sale de límites o colisiona con algún obstáculo."""
    if limites is not None:
        max_w, max_h = limites
        if x < 0.0 or y < 0.0 or (x + w) > max_w or (y + h) > max_h:
            return True

    if obstaculos:
        for ox, oy, ow, oh in obstaculos:
            if aabb_colisiona(x, y, w, h, ox, oy, ow, oh):
                return True
    return False


def _resolver_eje_1d(pos, otro, tam, otro_tam, delta, max_limite=None, obstaculos=None, es_eje_x=True):
    """
    Resuelve un desplazamiento continuo 1D (swept AABB) contra límites y TODOS los obstáculos,
    evitando break temprano, saltos de paredes finas y falsas colisiones por redondeo.
    Retorna (nueva_pos, toco_inicio, toco_fin).
    """
    nueva = pos + delta
    toco_inicio = False
    toco_fin = False

    if max_limite is not None:
        if nueva < 0.0:
            nueva = 0.0
            toco_inicio = True
        elif nueva + tam >= max_limite:
            nueva = float(max_limite - tam)
            toco_fin = True

    if delta == 0.0 or not obstaculos:
        return nueva, toco_inicio, toco_fin

    for ox, oy, ow, oh in obstaculos:
        o_pos, o_tam = (ox, ow) if es_eje_x else (oy, oh)
        o_otro, o_otro_tam = (oy, oh) if es_eje_x else (ox, ow)

        # Descartar primero si no hay solapamiento en el eje perpendicular
        if not (otro + EPSILON < o_otro + o_otro_tam and o_otro + EPSILON < otro + otro_tam):
            continue

        swept_inicio = min(pos, nueva)
        swept_fin = max(pos, nueva) + tam

        if delta >= 0.0:
            if swept_inicio + EPSILON < o_pos + o_tam and o_pos + EPSILON < swept_fin:
                if pos + tam <= o_pos + EPSILON:
                    tope = float(o_pos - tam)
                    if tope <= nueva:
                        nueva = tope
                        toco_fin = True
                else:
                    pen_izq = (pos + tam) - o_pos
                    pen_der = (o_pos + o_tam) - pos
                    if pen_izq <= pen_der:
                        nueva = min(nueva, pos)
                        toco_fin = True
        else:
            if swept_inicio + EPSILON < o_pos + o_tam and o_pos + EPSILON < swept_fin:
                if pos >= o_pos + o_tam - EPSILON:
                    tope = float(o_pos + o_tam)
                    if tope >= nueva:
                        nueva = tope
                        toco_inicio = True
                else:
                    pen_izq = (pos + tam) - o_pos
                    pen_der = (o_pos + o_tam) - pos
                    if pen_der <= pen_izq:
                        nueva = max(nueva, pos)
                        toco_inicio = True

    return nueva, toco_inicio, toco_fin


def resolver_eje_x(x, y, w, h, dx, limites=None, obstaculos=None):
    """Resuelve desplazamiento horizontal continuo evaluando todos los obstáculos."""
    max_w = limites[0] if limites is not None else None
    nx, _, _ = _resolver_eje_1d(x, y, w, h, dx, max_limite=max_w, obstaculos=obstaculos, es_eje_x=True)
    return nx


def resolver_eje_y(
    x,
    y,
    w,
    h,
    dy,
    limites=None,
    obstaculos=None,
    plataformas_atravesables=None,
    plataformas_ignoradas=None,
    deltas_plataformas=None,
):
    """
    Resuelve el desplazamiento vertical continuo contra obstáculos sólidos y
    plataformas atravesables desde abajo (one-way) cuando dy >= 0.
    Retorna (ny, bloqueo_vy, en_suelo).
    """
    max_h = limites[1] if limites is not None else None
    ny, toco_techo, en_suelo = _resolver_eje_1d(
        y, x, h, w, dy, max_limite=max_h, obstaculos=obstaculos, es_eje_x=False
    )

    if dy >= 0.0 and plataformas_atravesables:
        ignoradas_idx = set(plataformas_ignoradas or ())
        for idx, plat in enumerate(plataformas_atravesables):
            if idx in ignoradas_idx or plat in ignoradas_idx:
                continue
            ox, oy, ow, oh = plat
            if not (x + EPSILON < ox + ow and ox + EPSILON < x + w):
                continue
            dy_plat = 0.0
            if deltas_plataformas and idx < len(deltas_plataformas):
                dy_plat = deltas_plataformas[idx][1]
            margen_subida = max(0.0, -dy_plat) + EPSILON
            # Solo aterriza si venía por encima de la superficie (ajustando si la plataforma subió)
            if y + h <= oy + margen_subida and ny + h > oy + EPSILON:
                tope = float(oy - h)
                if tope <= ny:
                    ny = tope
                    en_suelo = True

    return ny, (toco_techo or en_suelo), en_suelo


def resolver_eje_y_simple(x, y, w, h, dy, limites=None, obstaculos=None):
    """Resuelve desplazamiento vertical top-down."""
    max_h = limites[1] if limites is not None else None
    ny, _, _ = _resolver_eje_1d(y, x, h, w, dy, max_limite=max_h, obstaculos=obstaculos, es_eje_x=False)
    return ny


def _intentar_deslizar_esquina(
    pos_fija, pos_mov, tam_fijo, tam_mov, delta, max_fijo, max_mov, obstaculos, limites, es_mov_y, tolerancia
):
    """Asiste el deslizamiento lateral si el movimiento en 1 eje roza una esquina por <= tolerancia px."""
    resolver_mov = resolver_eje_y_simple if es_mov_y else resolver_eje_x
    if es_mov_y:
        res = resolver_mov(pos_fija, pos_mov, tam_fijo, tam_mov, delta, limites, obstaculos)
    else:
        res = resolver_mov(pos_mov, pos_fija, tam_mov, tam_fijo, delta, limites, obstaculos)

    if abs(res - (pos_mov + delta)) <= EPSILON:
        return (pos_fija, res) if es_mov_y else (res, pos_fija)

    objetivo_mov = pos_mov + delta
    if max_mov is not None:
        objetivo_mov = max(0.0, min(objetivo_mov, float(max_mov - tam_mov)))

    for ox, oy, ow, oh in obstaculos:
        rx, ry = (pos_fija, objetivo_mov) if es_mov_y else (objetivo_mov, pos_fija)
        rw, rh = (tam_fijo, tam_mov) if es_mov_y else (tam_mov, tam_fijo)
        if not aabb_colisiona(rx, ry, rw, rh, ox, oy, ow, oh):
            continue

        o_fijo, o_tam_fijo = (ox, ow) if es_mov_y else (oy, oh)
        solape_neg = (pos_fija + tam_fijo) - o_fijo
        solape_pos = (o_fijo + o_tam_fijo) - pos_fija

        candidatos = []
        if 0.0 < solape_neg <= tolerancia:
            candidatos.append(float(o_fijo - tam_fijo))
        if 0.0 < solape_pos <= tolerancia:
            candidatos.append(float(o_fijo + o_tam_fijo))

        for cand in candidatos:
            if max_fijo is not None and (cand < 0.0 or cand + tam_fijo > max_fijo):
                continue
            cx, cy = (cand, objetivo_mov) if es_mov_y else (objetivo_mov, cand)
            if not colisiona_con_obstaculos(cx, cy, rw, rh, obstaculos, limites):
                paso = min(abs(delta), abs(cand - pos_fija))
                nuevo_fijo = pos_fija + paso if cand > pos_fija else pos_fija - paso
                px, py = (nuevo_fijo, pos_mov) if es_mov_y else (pos_mov, nuevo_fijo)
                if not colisiona_con_obstaculos(px, py, rw, rh, obstaculos, limites):
                    if es_mov_y:
                        nuevo_mov = resolver_eje_y_simple(nuevo_fijo, pos_mov, tam_fijo, tam_mov, delta, limites, obstaculos)
                        return nuevo_fijo, nuevo_mov
                    nuevo_mov = resolver_eje_x(pos_mov, nuevo_fijo, tam_mov, tam_fijo, delta, limites, obstaculos)
                    return nuevo_mov, nuevo_fijo

    return (pos_fija, res) if es_mov_y else (res, pos_fija)


def mover_top_down(x, y, w, h, dx, dy, limites=None, obstaculos=None, tolerancia_esquina=8.0):
    """
    Mueve una entidad en 2D top-down con ajuste exacto al borde de muros
    y asistencia suave en esquinas para doblar sin engancharse en pasillos.
    """
    max_w, max_h = limites if limites is not None else (None, None)
    if obstaculos and tolerancia_esquina > 0.0:
        if dx == 0.0 and dy != 0.0:
            return _intentar_deslizar_esquina(
                x, y, w, h, dy, max_w, max_h, obstaculos, limites, es_mov_y=True, tolerancia=tolerancia_esquina
            )
        if dy == 0.0 and dx != 0.0:
            return _intentar_deslizar_esquina(
                y, x, h, w, dx, max_h, max_w, obstaculos, limites, es_mov_y=False, tolerancia=tolerancia_esquina
            )

    nx = resolver_eje_x(x, y, w, h, dx, limites, obstaculos)
    ny = resolver_eje_y_simple(nx, y, w, h, dy, limites, obstaculos)
    return nx, ny
