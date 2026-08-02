package com.ssafy.bomi.care.web;

import com.ssafy.bomi.care.web.dto.MedicationDto;
import com.ssafy.bomi.care.web.dto.MedicationResponseDto;
import com.ssafy.bomi.care.web.dto.ScheduleDto;
import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 가디언 웹 돌봄기록 조회 API (일정·복약). 단일 어르신 전제(P0)라 경로에 elderId 없음.
 * 접두: {@code /api/v1/care-records} (FE API_ENDPOINTS 와 일치).
 */
@RestController
@RequestMapping("/api/v1/care-records")
public class CareRecordController {

    private final CareRecordQueryService service;

    public CareRecordController(CareRecordQueryService service) {
        this.service = service;
    }

    @GetMapping("/schedules")
    public List<ScheduleDto> getSchedules() {
        return service.getSchedules();
    }

    @GetMapping("/medications")
    public List<MedicationDto> getMedications() {
        return service.getMedications();
    }

    @GetMapping("/medication-responses")
    public List<MedicationResponseDto> getMedicationResponses() {
        return service.getTodayMedicationResponses();
    }
}
