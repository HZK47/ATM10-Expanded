# Plague Bringer for fully charged native spear jabs

A direct, fully charged main-hand jab with a native Backported Spears weapon can apply its existing Plague Bringer effect. Apply the enchantment normally, let the regular attack indicator refill, and use the native jab. The first accepted contact that reduces a target's health or absorption can use the jab's single delivery opportunity.

The dedicated-server adapter binds the native action to its authenticated sender before the native handler acts. For eligible Survival attacks it ties the effect to the exact main-hand spear, accepted native hit and current jab. The usual spear charge remains a separate route. Quick jabs, other weapon families and secondary hits retain native damage. The existing effect selection, rank, duration, targeting and countermeasures still govern eligible hits.

Run `python -B development/experiments/plague-spear-jab-delivery/build.py` to assemble the dedicated JAR against the selected Integrated.197 providers. The versioned successor uses the same `atmxspeardelivery` mod ID. Stop the server and restore the previous JAR to roll back. The acceptance track still needs native Mixin application, combat under a real account and live interaction timing.
