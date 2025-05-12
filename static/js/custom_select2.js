$(document).ready(function() {
    function initializeSelect2(selector) {
        // Check if the selector is a jQuery object or a string
        var $elements;
        if (typeof selector === 'string') {
            $elements = $(selector);
        } else { // Assuming it's already a jQuery object
            $elements = selector;
        }

        // Ensure elements exist before trying to initialize
        if ($elements.length > 0) {
            $elements.select2({
                placeholder: "Type to search...",
                allowClear: true,
                width: '100%', // Ensures it fits well within Bootstrap columns
                theme: "bootstrap-5" // Uncomment if using a Bootstrap 5 theme for Select2
            });
        }
    }

    // Initialize on page load for existing selects with the target class
    initializeSelect2('.select2-fuzzy');

    // Store the function globally so it can be called from other scripts,
    // particularly for initializing Select2 on dynamically added elements.
    window.initializeSelect2ForElement = initializeSelect2;
});
