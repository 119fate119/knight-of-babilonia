import pytest


def apply_damage(current_hp: int, incoming_damage: int) -> int:
    effective_damage = max(0, incoming_damage)
    return max(0, current_hp - effective_damage)


def clamp_position(x: int, y: int, width: int, height: int) -> tuple[int, int]:
    if width <= 0 or height <= 0:
        raise ValueError("Las dimensiones del tablero deben ser positivas")
    clamped_x = max(0, min(x, width - 1))
    clamped_y = max(0, min(y, height - 1))
    return clamped_x, clamped_y


def test_damage_never_goes_below_zero():
    assert apply_damage(100, 35) == 65
    assert apply_damage(100, 150) == 0


def test_non_positive_damage_does_not_heal():
    assert apply_damage(50, 0) == 50
    assert apply_damage(50, -20) == 50


def test_clamp_position_within_bounds():
    assert clamp_position(-3, 12, 10, 10) == (0, 9)
    assert clamp_position(4, 5, 10, 10) == (4, 5)
