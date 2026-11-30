var tblProcessing;

$(function () {
    tblProcessing = $('#data').DataTable({
        responsive: true,
        autoWidth: false,
        destroy: true,
        deferRender: true,
        processing: true,
        serverSide: true,
        ajax: {
            url: window.location.pathname,
            type: 'POST',
            data: function (d) {
                d.action = 'searchdata';
                d.analyzed_by = $('#id_filter_analyst').val() || '';
                d.date_start = $('#id_filter_date_start').val() || '';
                d.date_end = $('#id_filter_date_end').val() || '';
                d.analytical_method = $('#id_filter_analytical_method').val() || '';
                d.concentration_min = $('#id_filter_concentration_min').val() || '';
                d.concentration_max = $('#id_filter_concentration_max').val() || '';
                d.sample = $('#id_filter_sample').val() || '';
            }
        },
        columns: [
            {"data": "analyzed_by", "orderable": true},
            {"data": "analyzed_date", "orderable": true},
            {"data": "sample_analysis.analytical_method", "orderable": true},
            {"data": "concentration_sample_display", "orderable": true},
            {"data": "sample_analysis.sampling_process.number_sample", "orderable": true}
        ],
        columnDefs: [
            {
                targets: ['_all'],
                class: 'text-center',
            },
        ],
    });

    var clearingFilters = false;

    // Recarga al cambiar filtros (selects, fechas, concentración)
    $('.filter-control').on('change', function () {
        tblProcessing.ajax.reload();
    });

    // El datepicker no dispara 'change' al elegir en el calendario
    $('#id_filter_date_start, #id_filter_date_end').on('changeDate', function () {
        if (!clearingFilters) {
            tblProcessing.ajax.reload();
        }
    });

    // Recarga con debounce mientras se escribe el número de muestra
    var filterTimer;
    $('#id_filter_sample').on('keyup', function (event) {
        if (event.key === 'Enter') {
            clearTimeout(filterTimer);
            tblProcessing.ajax.reload();
            return;
        }
        clearTimeout(filterTimer);
        filterTimer = setTimeout(function () {
            tblProcessing.ajax.reload();
        }, 400);
    });

    // Limpia todos los filtros
    $('#btn_clear_filters').on('click', function () {
        clearingFilters = true;
        $('.filter-control').val('');
        $('.filter-control').each(function () {
            if (this.datepicker) {
                this.datepicker.setDate({clear: true});
            }
        });
        $('.select2').trigger('change.select2');
        clearingFilters = false;
        tblProcessing.ajax.reload();
    });
});
