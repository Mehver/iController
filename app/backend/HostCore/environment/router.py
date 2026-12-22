# SPDX-License-Identifier: BSD-3-Clause AND LicenseRef-MITNC-1.0
"""Explicit feature selection. Registration never constructs providers."""

from dataclasses import dataclass

from .context import EnvContext


class RegistrationError(ValueError):
    pass


class FeatureNotSupported(RuntimeError):
    pass


class FeatureInitializationError(RuntimeError):
    def __init__(self, feature, reason, cause):
        self.feature, self.reason, self.cause = feature, reason, cause
        super().__init__(f'{feature} initialization failed: {reason}')


class FallbackProvider:
    """Explicit fallback contract for trusted unsupported/pure/simulated providers.

    This marker is not a sandbox: factory authors remain responsible for safe
    construction and operations. The router validates the result only.
    """


class UnsupportedFeature(FallbackProvider):
    """Safe fallback result, never a successful hardware operation."""

    status = 'unsupported'

    def __init__(self, feature, context):
        self.feature = feature
        self.reason = f'{feature} is unavailable for {context.os_name}/{context.host}/{context.packaging}.'

    def require_supported(self):
        raise FeatureNotSupported(self.reason)


@dataclass(frozen=True)
class _Binding:
    factory: object
    os_name: str | None
    host: str | None
    packaging: str | None
    priority: int

    @property
    def selector(self):
        return self.os_name, self.host, self.packaging

    def matches(self, context):
        return all(expected is None or expected == actual for expected, actual in zip(
            self.selector, (context.os_name, context.host, context.packaging)))


class EnvironmentRouter:
    """Build on one composition thread, freeze, then resolve on any thread.

    Factories receive context as a keyword argument. Every resolve constructs a
    fresh provider; thread-affine handles remain the provider's responsibility.
    """

    def __init__(self, context: EnvContext):
        self._context = context
        self._features = {}
        self._selected = {}
        self._frozen = False

    @property
    def context(self):
        return self._context

    def _mutable(self):
        if self._frozen:
            raise RegistrationError('Environment router is frozen.')

    def register(self, feature, *, fallback=None):
        self._mutable()
        if not isinstance(feature, str) or not feature or feature in self._features:
            raise RegistrationError(f'Invalid or duplicate feature: {feature!r}')
        if not callable(fallback):
            raise RegistrationError(f'{feature} requires a safe fallback factory.')
        self._features[feature] = (fallback, [])
        return self

    def bind(self, feature, factory, *, os_name=None, host=None, packaging=None, priority=10):
        self._mutable()
        if feature not in self._features:
            raise RegistrationError(f'Unknown feature: {feature!r}')
        if not callable(factory) or type(priority) is not int:
            raise RegistrationError('Binding requires a factory and integer priority.')
        if os_name is not None and (not isinstance(os_name, str) or not os_name):
            raise RegistrationError('Invalid OS selector.')
        if host is not None and host not in ('cli', 'qt_gui', 'preview'):
            raise RegistrationError('Invalid host selector.')
        if packaging is not None and packaging not in ('source', 'pyinstaller'):
            raise RegistrationError('Invalid packaging selector.')
        binding = _Binding(factory, os_name, host, packaging, priority)
        if binding.selector == (None, None, None):
            raise RegistrationError('Use the declared fallback for an unconditional factory.')
        bindings = self._features[feature][1]
        if any(existing.selector == binding.selector for existing in bindings):
            raise RegistrationError(f'Duplicate selector for {feature}: {binding.selector}')
        bindings.append(binding)
        return self

    def _select(self, feature):
        fallback, bindings = self._features[feature]
        matches = [binding for binding in bindings if binding.matches(self.context)]
        if not matches:
            return fallback, True
        highest = max(binding.priority for binding in matches)
        winners = [binding for binding in matches if binding.priority == highest]
        if len(winners) != 1:
            raise RegistrationError(f'Ambiguous bindings for {feature} at priority {highest}.')
        return winners[0].factory, False

    def freeze(self):
        if not self._frozen:
            # Validate this known context before publishing; never run factories.
            selected = {feature: self._select(feature) for feature in self._features}
            self._selected = selected
            self._frozen = True
        return self

    def resolve(self, feature):
        if feature not in self._features:
            raise RegistrationError(f'Unknown feature: {feature!r}')
        if not self._frozen:
            raise RegistrationError('Freeze the router before resolving features.')
        try:
            factory, is_fallback = self._selected[feature]
            provider = factory(context=self.context)
            if provider is None:
                raise TypeError('Factory returned None instead of a provider.')
            if is_fallback and not isinstance(provider, FallbackProvider):
                raise TypeError('Fallback factory must return an explicit FallbackProvider.')
            return provider
        except Exception as cause:
            # A selected implementation failed: do not try fallback or another binding.
            raise FeatureInitializationError(feature, str(cause) or type(cause).__name__, cause) from cause
