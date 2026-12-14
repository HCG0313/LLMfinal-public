
import copy

class FinancialDispatcher:

    def __init__(self, executor):

        if not callable(executor):
            raise TypeError("INVALID_EXECUTOR")

        self.executor = executor

    def execute(self, request):

        envelope = {
            "dispatch_status": None,
            "result": None,
            "error_code": None,
            "development_only": True,
            "mentor_delivery_allowed": False,
            "production_approved": False
        }

        if not isinstance(request, dict):

            envelope.update({
                "dispatch_status": "rejected",
                "error_code": "INVALID_REQUEST_TYPE"
            })

            return envelope

        original = copy.deepcopy(request)
        payload = copy.deepcopy(request)

        try:
            result = self.executor(payload)

        except Exception as exc:

            envelope.update({
                "dispatch_status": "executor_exception",
                "error_code": "EXECUTOR_EXCEPTION",
                "exception_type": type(exc).__name__,
                "exception_message": str(exc)
            })

            return envelope

        if request != original:
            raise RuntimeError(
                "CALLER_REQUEST_MUTATED"
            )

        envelope.update({
            "dispatch_status": "executed",
            "result": copy.deepcopy(result),
            "executor_input_mutated": (
                payload != original
            )
        })

        return envelope
