from pathlib import Path

from roadcount.config import AppConfig, SpeedConfig


def test_yaml_load_and_scaling():
    cfg = AppConfig.from_yaml(Path(__file__).parents[1] / "configs" / "highway_demo.yaml")
    assert cfg.experiment == "highway_demo"
    assert len(cfg.lines) == 1
    scaled = cfg.scaled_lines(640, 360)
    assert scaled[0].p1 == (12.0, 227.5)
    assert scaled[0].p2 == (628.0, 227.5)
    assert scaled[0].positive_label == "toward"


def test_speed_scale_is_inversely_proportional():
    cfg = AppConfig()
    cfg.speed = SpeedConfig(enabled=True, y_far=250, y_near=650, m_per_px_far=0.07, m_per_px_near=0.018)
    scaled = cfg.scaled_speed(720, 360)
    assert scaled.y_far == 125
    assert abs(scaled.m_per_px_far - 0.14) < 1e-9
    assert abs(cfg.speed.meters_per_pixel(250) - 0.07) < 1e-9
    assert abs(cfg.speed.meters_per_pixel(650) - 0.018) < 1e-9


def test_with_line_y():
    cfg = AppConfig.from_yaml(Path(__file__).parents[1] / "configs" / "highway_demo.yaml")
    moved = cfg.with_line_y(333)
    assert moved.lines[0].p1[1] == 333
    assert moved.lines[0].p2[1] == 333
    # Original is untouched.
    assert cfg.lines[0].p1[1] == 455
