from roadcount.config import LineConfig, SpeedConfig
from roadcount.counter import Detection, LineCrossingCounter


def det(tid, x, y, cls="car", conf=0.9):
    # bbox whose bottom-centre is (x, y)
    return Detection(track_id=tid, class_id=2, class_name=cls, bbox=(x - 20, y - 40, x + 20, y), confidence=conf)


def horizontal_line():
    return [LineConfig(id="L", p1=(0, 100), p2=(400, 100), positive_label="toward", negative_label="away")]


def test_counts_once_when_crossing_downward():
    counter = LineCrossingCounter(horizontal_line(), min_step_pixels=1.0)
    assert counter.update([det(1, 100, 60)], 0.0, 0) == []
    assert counter.update([det(1, 100, 90)], 0.1, 1) == []
    events = counter.update([det(1, 100, 120)], 0.2, 2)
    assert len(events) == 1
    assert events[0].direction == "toward"
    assert events[0].track_id == 1
    # Staying inside cannot trigger again; crossing back cannot trigger again.
    assert counter.update([det(1, 100, 150)], 0.3, 3) == []
    assert counter.update([det(1, 100, 70)], 0.5, 4) == []
    assert len(counter.events) == 1


def test_counts_upward_as_negative_direction():
    counter = LineCrossingCounter(horizontal_line(), min_step_pixels=1.0)
    counter.update([det(2, 120, 140)], 0.0, 0)
    events = counter.update([det(2, 120, 70)], 0.2, 1)
    assert len(events) == 1
    assert events[0].direction == "away"


def test_intersection_outside_finite_segment_is_ignored():
    # Line spans x=100..300; vehicle moves at x=350.
    line = [LineConfig(id="L", p1=(100, 100), p2=(300, 100), positive_label="toward", negative_label="away")]
    counter = LineCrossingCounter(line)
    counter.update([det(3, 350, 80)], 0.0, 0)
    assert counter.update([det(3, 350, 120)], 0.2, 1) == []


def test_two_tracks_and_two_classes():
    counter = LineCrossingCounter(horizontal_line(), min_step_pixels=1.0)
    counter.update([det(1, 80, 70, "car"), det(2, 200, 130, "truck")], 0.0, 0)
    events = counter.update([det(1, 80, 130, "car"), det(2, 200, 70, "truck")], 0.2, 1)
    assert {(e.track_id, e.direction, e.class_name) for e in events} == {
        (1, "toward", "car"),
        (2, "away", "truck"),
    }


def test_small_jitter_does_not_count():
    counter = LineCrossingCounter(horizontal_line(), min_step_pixels=4.0)
    counter.update([det(4, 100, 98)], 0.0, 0)
    counter.update([det(4, 100, 101)], 0.1, 1)
    counter.update([det(4, 100, 99)], 0.2, 2)
    assert counter.events == []


def test_speed_estimation_uses_calibration():
    speed = SpeedConfig(enabled=True, y_far=100, y_near=200, m_per_px_far=0.1, m_per_px_near=0.1, min_kmh=1, max_kmh=200, smoothing_frames=5)
    counter = LineCrossingCounter(horizontal_line(), min_step_pixels=1.0, speed=speed)
    # 100 px/s * 0.1 m/px = 10 m/s = 36 km/h
    for i, y in enumerate([70, 80, 90, 100, 110, 120, 130]):
        events = counter.update([det(5, 100, y)], i / 10, i)
        if events:
            assert 35.0 <= events[0].speed_kmh <= 37.0
            break
    else:
        raise AssertionError("crossing event was not emitted")


def test_stale_track_is_removed():
    counter = LineCrossingCounter(horizontal_line(), stale_seconds=1.0)
    counter.update([det(9, 100, 50)], 0.0, 0)
    assert 9 in counter.tracks
    counter.update([det(10, 100, 50)], 2.0, 1)
    assert 9 not in counter.tracks
