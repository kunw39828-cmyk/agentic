from app.data.db import init_database


def main() -> None:
    init_database(force_reseed=False)
    print("travel_data.db initialized")


if __name__ == "__main__":
    main()
