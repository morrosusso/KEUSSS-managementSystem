from academics.models import SchoolClass
from .models import Application, Student, PlacementRule


def class_load(school_class):
    return (Student.objects.filter(current_class=school_class, status="ACTIVE").count()
            + Application.objects.filter(assigned_class=school_class, status="PENDING").count())


def has_room(school_class):
    return class_load(school_class) < school_class.capacity


def suggest_class(app):
    """Class chosen by the placement rules (or a balanced stream for grades 7-9). None if no rule matches."""
    agg = app.aggregate
    if agg is not None:
        rules = PlacementRule.objects.filter(is_active=True, grade=app.applying_for_grade,
                                             track=app.applying_for_track).order_by("min_aggregate")
        for r in rules:
            if r.min_aggregate <= agg <= r.max_aggregate and has_room(r.target_class):
                return r.target_class
    if app.applying_for_grade <= 9:
        classes = [c for c in SchoolClass.objects.filter(grade=app.applying_for_grade) if has_room(c)]
        if classes:
            return min(classes, key=class_load)
    return None


def apply_placement(app, force=False):
    """Set app.assigned_class from the rules unless staff chose it by hand (placement_auto False)."""
    if app.status == Application.Status.ACCEPTED:
        return app.assigned_class
    if force or app.placement_auto or not app.assigned_class:
        c = suggest_class(app)
        app.assigned_class = c
        app.placement_auto = True
        app.save(update_fields=["assigned_class", "placement_auto"])
    return app.assigned_class
