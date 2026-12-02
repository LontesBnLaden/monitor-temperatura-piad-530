from pathlib import Path

import numpy as np
import tensorflow as tf


LIMIT = 25.0
SEED = 42
PROJECT_DIR = Path(__file__).resolve().parent


def main():
    tf.keras.utils.set_random_seed(SEED)
    rng = np.random.default_rng(SEED)
    temperatures = rng.uniform(15.0, 35.0, 5000).astype(np.float32)
    labels = (temperatures >= LIMIT).astype(np.float32)

    permutation = rng.permutation(len(temperatures))
    split = int(len(temperatures) * 0.80)
    train_indices = permutation[:split]
    evaluation_indices = permutation[split:]
    x_train = temperatures[train_indices]
    y_train = labels[train_indices]
    x_eval = temperatures[evaluation_indices]
    y_eval = labels[evaluation_indices]

    # Centrar la entrada en el umbral fija el punto de decisión en 25 °C.
    x_train = ((x_train - LIMIT) / 10.0).reshape(-1, 1)
    x_eval = ((x_eval - LIMIT) / 10.0).reshape(-1, 1)

    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(1,)),
        tf.keras.layers.Dense(
            1,
            activation="sigmoid",
            use_bias=False,
            kernel_initializer=tf.keras.initializers.Constant(1.0),
        ),
    ])
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.01),
        loss="binary_crossentropy",
        metrics=["accuracy"],
    )
    model.fit(x_train, y_train, epochs=25, batch_size=64, verbose=1)
    _, accuracy = model.evaluate(x_eval, y_eval, verbose=0)
    print(f"Precision de evaluacion: {accuracy * 100:.2f}%")

    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    tflite_model = converter.convert()
    model_path = PROJECT_DIR / "modelo.tflite"
    try:
        with model_path.open("wb") as output:
            output.write(tflite_model)
    except OSError as error:
        raise OSError(
            f"No se pudo actualizar {model_path.name}. Cierra el panel del monitor "
            "si está abierto y vuelve a ejecutar el entrenamiento."
        ) from error

    print(f"Modelo creado: {model_path.name} ({model_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
