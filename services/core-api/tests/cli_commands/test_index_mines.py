from unittest.mock import patch

import pytest

from app.cli_commands.index_mines import index_mines


def test_index_mines_requires_explicit_scope():
    with pytest.raises(ValueError, match='Specify at least one'):
        index_mines()


def test_index_mines_command_queues_selected_mines(app, cli_runner):
    with patch(
        'app.cli_commands.index_mines.index_mines',
        return_value=(2, 1),
    ) as queue_runs:
        result = cli_runner.invoke(
            args=[
                'index-mines',
                '--mine-guid',
                'mine-1',
                '--mine-guid',
                'mine-2',
                '--source-type',
                'mine_document',
                '--mode',
                'full',
            ]
        )

    assert result.exit_code == 0
    assert 'Queued 2 mine indexing run(s); skipped 1.' in result.output
    queue_runs.assert_called_once_with(
        mine_guids=['mine-1', 'mine-2'],
        source_types=['mine_document'],
        mode='full',
        include_all=False,
    )
