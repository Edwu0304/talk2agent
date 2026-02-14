def test_select_input_device_index_by_name_pattern_picks_first_match():
    from speech_ptt.device_select import select_input_device_index

    devices = [
        {"name": "Mic A", "max_input_channels": 1},
        {"name": "麥克風排列 3 ()", "max_input_channels": 1},
        {"name": "麥克風排列 3 (duplicate)", "max_input_channels": 1},
    ]
    assert select_input_device_index(devices, name_pattern="麥克風排列 3") == 1


def test_select_input_device_index_by_name_pattern_ignores_non_inputs():
    from speech_ptt.device_select import select_input_device_index

    devices = [
        {"name": "麥克風排列 3 ()", "max_input_channels": 0},
        {"name": "麥克風排列 3 ()", "max_input_channels": 2},
    ]
    assert select_input_device_index(devices, name_pattern="麥克風排列 3") == 1


def test_select_input_device_index_by_name_pattern_raises_when_not_found():
    from speech_ptt.device_select import select_input_device_index

    devices = [{"name": "Mic A", "max_input_channels": 1}]
    try:
        select_input_device_index(devices, name_pattern="麥克風排列 3")
    except ValueError as e:
        assert "not found" in str(e).lower()
    else:
        raise AssertionError("expected ValueError")

