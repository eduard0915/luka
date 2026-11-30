var tblMassiveAnalysis;

$(function () {
    tblMassiveAnalysis = $('#data').DataTable({
        responsive: true,
        autoWidth: false,
        destroy: true,
        deferRender: true,
        processing: true,
        serverSide: true,
        searching: false,
        ajax: {
            url: window.location.pathname,
            type: 'POST',
            data: function (d) {
                d.action = 'searchdata';
                d.start_date = $('#id_start_date').val();
                d.end_date = $('#id_end_date').val();
                d.analized_by = $('#id_analized_by').val();
                d.analytical_method = $('#id_analytical_method').val();
                d.sample = $('#id_sample').val();
                d.product = $('#id_product').val();
                d.metal = $('#id_metal').val();
                d.result_min = $('#id_result_min').val();
                d.result_max = $('#id_result_max').val();
            }
        },
        columns: [
            {"data": "sampling_process", "orderable": true},
            {"data": "product", "orderable": false},
            {"data": "analytical_method", "orderable": true},
            {"data": "metal", "orderable": true},
            {"data": "result", "orderable": true},
            {"data": "date_analysis", "orderable": true},
            {"data": "analized_by", "orderable": true}
        ],
        columnDefs: [
            {
                targets: ['_all'],
                class: 'text-center',
                defaultContent: '-'
            },
        ],
        order: [[5, 'desc']],
        language: {
            url: "//cdn.datatables.net/plug-ins/1.10.21/i18n/Spanish.json"
        }
    });

    var clearingFilters = false;

    $('#id_start_date, #id_end_date, #id_analized_by, #id_analytical_method, #id_product, #id_metal, #id_result_min, #id_result_max').on('change', function () {
        tblMassiveAnalysis.ajax.reload();
    });

    // El datepicker no dispara 'change' al elegir en el calendario
    $('#id_start_date, #id_end_date').on('changeDate', function () {
        if (!clearingFilters) {
            tblMassiveAnalysis.ajax.reload();
        }
    });

    var searchTimeout = null;
    $('#id_sample').on('keyup', function () {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(function () {
            tblMassiveAnalysis.ajax.reload();
        }, 400);
    });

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
        tblMassiveAnalysis.ajax.reload();
    });
});
