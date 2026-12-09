from tbp_generator.core.filename_builder import next_available_filename, seed_from_content


def test_filename_uses_category_highlight_and_increment(tmp_path):
    seed = seed_from_content("HEAVENWOOD TO CELEBRATE", "HEAVENWOOD; COLISEU BOX")
    first = next_available_filename(tmp_path, "NEWS", seed)
    assert first.name == "news_heavenwood_001.png"
    first.touch()
    second = next_available_filename(tmp_path, "NEWS", seed)
    assert second.name == "news_heavenwood_002.png"
