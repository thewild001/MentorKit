from pathlib import Path

def test_bash_menus_do_not_use_post_increment_or_post_decrement():
    bootstrap = Path(__file__).resolve().parents[1] / 'bootstrap.sh'
    source = bootstrap.read_text(encoding='utf-8')

    # Under set -e, ((cursor++)) returns status 1 when the old value is zero.
    # That aborts the installer on the first Down-arrow press.
    assert '((cursor++))' not in source
    assert '((cursor--))' not in source

    # Both scope and context selectors must use status-safe assignments.
    assert source.count('cursor=$((cursor + 1))') >= 2
    assert source.count('cursor=$((cursor - 1))') >= 2
