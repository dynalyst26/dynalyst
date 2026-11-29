"""What the notebook shows: math any viewer renders, and Plotly figures that never get lost."""
import pytest
import plotly.graph_objects as go

from dynalyst import notebook


def test_math_delimiters_become_dollars_outside_code():
    text = "Fast: \\(AP, AK\\). `\\(code\\)`\n\\[\n\\dot{x} = k\\,x\n\\]\nend"
    out = notebook.markdown_math(text)
    assert "Fast: $AP, AK$." in out
    assert "`\\(code\\)`" in out                      # code is left as written
    assert "\n$$\n\\dot{x} = k\\,x\n$$\n" in out


def test_a_figure_is_shown_as_html(monkeypatch):
    shown = []
    monkeypatch.setattr(notebook, "display", lambda x: shown.append(x))
    fig = go.Figure(go.Scatter(x=[1, 2], y=[3, 4]))
    notebook.show_figure(fig)
    assert len(shown) == 1 and "plotly" in shown[0].data.lower()


def test_an_answer_displays_its_plots_itself(monkeypatch, tmp_path):
    from dynalyst import notebook
    shown = []
    monkeypatch.setattr(notebook, "display", lambda x: shown.append(x))
    png = tmp_path / "a.png"
    png.write_bytes(bytes.fromhex("89504e470d0a1a0a"))
    notebook.show_answer(f"Before ![a plot]({png}) after ![gone](outputs/not_there.png) end")
    kinds = [type(x).__name__ for x in shown]
    assert kinds == ["Markdown", "Image", "Markdown", "Markdown", "Markdown"]
    assert "plot not found" in shown[3].data and notebook._same_file(png) in notebook._SHOWN


def test_a_path_with_spaces_and_brackets_and_a_repeated_link_show_once(monkeypatch, tmp_path):
    from dynalyst import notebook
    shown = []
    monkeypatch.setattr(notebook, "display", lambda x: shown.append(x))
    folder = tmp_path / "agent v3.1 (2)"
    folder.mkdir()
    png = folder / "a.png"
    png.write_bytes(bytes.fromhex("89504e470d0a1a0a"))
    notebook.show_answer(f"![plot [step 1]]({png}) and again ![plot]({png})")
    assert [type(x).__name__ for x in shown] == ["Image", "Markdown"]


def test_steps_are_hidden_by_default_and_shown_on_request(capsys):
    from dynalyst import notebook
    try:
        notebook.SHOW_STEPS = False
        with notebook.steps_hidden():
            print("CALL some_tool(...)")
        out = capsys.readouterr().out
        assert "CALL some_tool" not in out
        notebook.show_steps(True)
        with notebook.steps_hidden():
            print("CALL some_tool(...)")
        assert "CALL some_tool" in capsys.readouterr().out
    finally:
        notebook.SHOW_STEPS = False


def test_a_failed_run_shows_its_last_lines(capsys):
    from dynalyst import notebook
    notebook.SHOW_STEPS = False
    with pytest.raises(RuntimeError):
        with notebook.steps_hidden():
            print("the step that failed")
            raise RuntimeError("boom")
    assert "the step that failed" in capsys.readouterr().out


def test_the_returned_answer_is_text_that_jupyter_does_not_echo():
    from dynalyst import notebook
    a = notebook.Answer("Two folds, at p = -0.3849 and p = 0.3849.")
    assert isinstance(a, str) and a == "Two folds, at p = -0.3849 and p = 0.3849."
    assert a._ipython_display_() is None   # Jupyter calls this instead of printing the quoted text


def test_tables_show_their_first_rows_and_the_file(tmp_path, monkeypatch):
    import pandas as pd
    from dynalyst import notebook
    shown = []
    monkeypatch.setattr(notebook, "display", lambda obj, **kw: shown.append(obj))
    df = pd.DataFrame({"k1cat": range(40)})
    notebook._show_table(df, str(tmp_path / "scan.csv"))
    caption, table = shown
    assert "scan.csv" in caption.data and "first 15 of 40 rows" in caption.data
    assert len(table) == 15
