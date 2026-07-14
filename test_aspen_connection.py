"""
Temporary test for the shared AspenModel class.
"""

from simulation import AspenModel


def main():
    model = AspenModel()
    model.connect()

    print(
        "Aspen connection successful."
    )

    print(
        "Current Aspen status:",
        model.get_status(),
    )


if __name__ == "__main__":
    main()