"""Mostra a falha de CI simulada no #025 com a mesma regra nos dois modos."""

from argparse import ArgumentParser


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("versao", choices=("antes", "depois"))
    version = parser.parse_args().versao

    tickets = [(41, "new"), (42, "waiting_reply"), (43, "closed")]
    active_statuses = {"new"} if version == "antes" else {"new", "waiting_reply"}

    expected = [41, 42]
    actual = [number for number, status in tickets if status in active_statuses]
    print(f"check fila-ativa: esperado {expected}, obtido {actual}")
    return int(actual != expected)


if __name__ == "__main__":
    raise SystemExit(main())
