"""The jobs as the command lists them: make job, or python -m engine, with no job."""

from engine import __main__ as command
from engine import jobs


def test_every_job_says_in_one_sentence_what_it_does():
    said = jobs.what_each_does()
    assert list(said) == list(jobs.JOBS)
    unsaid = [name for name, does in said.items() if len(does) < 20]
    assert not unsaid, f"give these jobs a docstring that says what they do: {', '.join(unsaid)}"


def test_with_no_job_the_command_lists_every_job_and_what_it_does(capsys):
    assert command.main([]) == 0
    shown = capsys.readouterr().out
    assert all(f"  {name} " in shown and does in shown for name, does in jobs.what_each_does().items())


def test_an_unknown_job_is_refused_with_the_list(capsys):
    assert command.main(["sec-fetch"]) == 2
    said = capsys.readouterr()
    assert said.out == "" and "No job called sec-fetch." in said.err and "  clean-build " in said.err
