from contextlib import contextmanager

@contextmanager
def error_handler(name: str):
    """
    Prints the error message and what phase and step that triggered the error.
    """
    try:
        yield
    except Exception as e:
        print(f"Error during {name}: {type(e).__name__}: {e}")
        raise

class DataProcessor:
    """
    Config-driven pipeline engine.

    Reads a config dict of phases and steps, threading a shared 'context' dict through them.
    """
    def __init__(self, config:dict, context: dict, output_struct:str|dict):
        self.config = config
        self.context = context
        self.output_struct = output_struct

    def full_process(self, phase_to_skip: str=None):
        """
        Runs every phase in config order.
        """
        for phase_name in self.config.keys():
            if phase_name == phase_to_skip:
                break
            self.run_process(phase_name)

    def run_process(self, phase_name: str = ""):
        """
        Gets the config dict of the phase, and runs through all steps within it.
        If no inputs and/or outputs are provided in that step of the config, it uses default_io.
        If the specific step fails, an error is raised.
        """
        phase_dict = self.config[phase_name]
        default_io = phase_dict.get("default_io", None)
        for step in phase_dict["steps"]:
            with error_handler(step["func"].__name__+f"() during {phase_name} phase"):
                self._run_step(step, default_io)

    def _run_step(self, step: dict, default_io: str | None = None):
        """
        Runs the function of a step, where the default_io is used if no input/output is provided.
        The output is injected into the context, replacing the value if the key already exists.
        """

        # Loads the function
        func = step["func"]

        # Loads the function inputs and parameters
        default_input = {"df": default_io} if default_io else {}
        inputs = {
            arg: self.context[key]
            for arg, key in step.get("inputs", default_input).items()
        }
        step_params = step.get("params", {})

        # Runs the function
        result = func(**inputs, **step_params)

        # Transfers the function output into the context
        default_output = [default_io] if default_io else []
        outputs = step.get("outputs", default_output)
        output_values = result if len(outputs) > 1 else [result]
        self.context.update(dict(zip(outputs, output_values)))

    def get_output(self):
        output_struct = self.output_struct
        output = {}
        if isinstance(output_struct, dict):
            for key, value in output_struct.items():
                output[key] = self.context[value]
            return output
        elif isinstance(output_struct, str):
            return self.context[output_struct]
        else:
            raise TypeError(f"{type(self).__name__}.output_struct must be a str or dict, got {type(output).__name__}")
